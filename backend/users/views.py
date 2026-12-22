from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from rest_framework import serializers, status
from rest_framework.decorators import (
    api_view,
    parser_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from core.tenancy import membership_of
from core.throttles import PerIPThrottle, PerUserThrottle

from . import tokens
from .emails import queue_password_reset, queue_verification
from .models import User
from .serializers import RegisterSerializer
from .session import set_refresh_cookie


class RegisterThrottle(PerIPThrottle):
    """Each sign-up emails the address it was given: nobody can use it to flood an inbox.
    Cloudflare Turnstile comes in PR F."""

    scope = 'register'


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        queue_verification(user)
        return Response(
            {'message': 'Usuario creado exitosamente', 'email': user.email},
            status=status.HTTP_201_CREATED,
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    """Who is logged in and what they can do, so the panel shows the right menu."""
    membership = membership_of(request.user)
    professional = membership.professional if membership else None
    return Response(
        {
            'email': request.user.email,
            'full_name': request.user.get_full_name(),
            'email_verified': request.user.email_verified_at is not None,
            'role': membership.role if membership else None,
            'business_name': membership.business.name if membership else None,
            'professional_id': professional.pk if professional else None,
        }
    )


# --- Forgotten password ------------------------------------------------------------------

LINK_EXPIRED = 'Este enlace ya no sirve. Pide uno nuevo.'
LINK_SENT = (
    'Si hay una cuenta con ese correo, te enviamos un enlace para crear una contraseña nueva.'
)


class EmailField(serializers.Serializer):
    email = serializers.EmailField(
        max_length=254,
        error_messages={
            'invalid': 'Escribe un correo completo, como nombre@gmail.com.',
            'blank': 'Escribe tu correo.',
            'required': 'Escribe tu correo.',
        },
    )

    def validate_email(self, value):
        if not value.isascii():
            # Lookalike letters (ı, ſ) match a real address in the database but would count
            # as a different email for the per-email limit
            raise serializers.ValidationError('Escribe el correo sin tildes ni letras especiales.')
        return value.lower()


class PasswordForgotThrottle(PerIPThrottle):
    scope = 'password_forgot'


class PasswordForgotEmailThrottle(PerIPThrottle):
    """Per email, whoever asks: nobody can fill someone's inbox with these emails."""

    scope = 'password_forgot_email'

    def get_cache_key(self, request, view):
        email = request.data.get('email') if isinstance(request.data, dict) else None
        if not isinstance(email, str) or not email.strip() or not email.isascii():
            return None  # the view refuses it anyway
        # Keyed by SECRET_KEY: the cache never holds anything that leads back to the email
        ident = salted_hmac('throttle.password_forgot', email.strip().lower()).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class PasswordResetThrottle(PerIPThrottle):
    scope = 'password_reset'


@never_cache
@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([PasswordForgotThrottle, PasswordForgotEmailThrottle])
@parser_classes([JSONParser])
def password_forgot(request):
    """Same answer whether the account exists or not, so nobody can find out who has one."""
    serializer = EmailField(data=request.data if isinstance(request.data, dict) else {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    user = User.objects.filter(
        email__iexact=serializer.validated_data['email'], is_active=True
    ).first()
    if user is not None:
        queue_password_reset(user)
    return Response({'message': LINK_SENT})


@never_cache
@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([PasswordResetThrottle])
@parser_classes([JSONParser])
def password_reset(request):
    data = request.data if isinstance(request.data, dict) else {}
    user = tokens.user_from_password_link(data.get('uid', ''), data.get('token', ''))
    if user is None:
        return Response({'error': LINK_EXPIRED}, status=status.HTTP_400_BAD_REQUEST)

    password = data.get('password')
    if not isinstance(password, str) or not password:
        return Response(
            {'password': ['Escribe tu contraseña nueva.']}, status=status.HTTP_400_BAD_REQUEST
        )
    try:
        validate_password(password, user=user)
    except ValidationError as error:
        return Response({'password': error.messages}, status=status.HTTP_400_BAD_REQUEST)

    # A new password hash ends every other session (CHECK_REVOKE_TOKEN) and the link itself
    user.set_password(password)
    # Opening a link we emailed proves the address is theirs
    user.email_verified_at = user.email_verified_at or timezone.now()
    user.save(update_fields=['password', 'email_verified_at'])

    refresh = RefreshToken.for_user(user)
    response = Response({'access': str(refresh.access_token)})
    set_refresh_cookie(response, refresh)
    return response


# --- Confirming the email ----------------------------------------------------------------

ALREADY_CONFIRMED = 'Tu correo ya estaba confirmado.'


class ConfirmEmailThrottle(PerIPThrottle):
    scope = 'email_confirm'


class ConfirmEmailResendThrottle(PerUserThrottle):
    scope = 'email_confirm_resend'


class ConfirmEmailResendDailyThrottle(PerUserThrottle):
    """The address isn't confirmed yet, so it may not be theirs: a daily cap too."""

    scope = 'email_confirm_resend_day'


@never_cache
@api_view(['POST'])
@permission_classes([AllowAny])  # the link may be opened on a phone with no session
@throttle_classes([ConfirmEmailThrottle])
@parser_classes([JSONParser])
def confirm_email(request):
    data = request.data if isinstance(request.data, dict) else {}
    user = tokens.user_from_verification_link(data.get('token', ''))
    if user is None:
        return Response(
            {'error': 'Este enlace ya no sirve. Pide uno nuevo desde tu cuenta.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    updated = User.objects.filter(pk=user.pk, email_verified_at=None).update(
        email_verified_at=timezone.now()
    )
    if not updated:
        return Response({'message': ALREADY_CONFIRMED})
    return Response({'message': '¡Listo! Tu correo está confirmado.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([ConfirmEmailResendThrottle, ConfirmEmailResendDailyThrottle])
def confirm_email_resend(request):
    if request.user.email_verified_at is not None:
        return Response({'message': ALREADY_CONFIRMED})
    queue_verification(request.user)
    return Response({'message': f'Te enviamos un enlace nuevo a {request.user.email}.'})
