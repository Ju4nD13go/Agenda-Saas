from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.decorators import (
    api_view,
    parser_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from core.openapi import MessageSerializer
from core.parsers import JSONParser
from core.tenancy import membership_of
from core.throttles import PerEmailThrottle, PerIPThrottle, PerUserThrottle
from notifications.services import send_email_changed_notice

from . import tokens
from .emails import queue_password_reset, queue_verification
from .models import User
from .serializers import (
    ChangeEmailSerializer,
    ConfirmEmailSerializer,
    EmailChangedSerializer,
    MeSerializer,
    PasswordResetSerializer,
    RegisterSerializer,
    SessionSerializer,
    SignedUpSerializer,
)
from .session import set_refresh_cookie


class RegisterThrottle(PerIPThrottle):
    """Each sign-up emails the address it was given: nobody can use it to flood an inbox.
    Cloudflare Turnstile comes in PR F."""

    scope = 'register'


@extend_schema(request=RegisterSerializer, responses={201: SignedUpSerializer})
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


@extend_schema(responses=MeSerializer)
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
# A confirmed email gets a new-password link; an unconfirmed one, a way to ask for help
LINK_SENT = 'Si hay una cuenta con ese correo, te enviamos un correo con los pasos para entrar.'


class PasswordForgotSerializer(serializers.Serializer):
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


class PasswordForgotEmailThrottle(PerEmailThrottle):
    """Per email, whoever asks: nobody can fill someone's inbox with these emails."""

    scope = 'password_forgot_email'


class PasswordResetThrottle(PerIPThrottle):
    scope = 'password_reset'


@never_cache
@extend_schema(request=PasswordForgotSerializer, responses=MessageSerializer)
@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([PasswordForgotThrottle, PasswordForgotEmailThrottle])
@parser_classes([JSONParser])
def password_forgot(request):
    """Same answer whether the account exists or not, so nobody can find out who has one."""
    serializer = PasswordForgotSerializer(
        data=request.data if isinstance(request.data, dict) else {}
    )
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    user = User.objects.filter(
        email__iexact=serializer.validated_data['email'], is_active=True
    ).first()
    if user is not None:
        queue_password_reset(user)
    return Response({'message': LINK_SENT})


@never_cache
@extend_schema(request=PasswordResetSerializer, responses=SessionSerializer)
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
    user.save(update_fields=['password'])

    refresh = RefreshToken.for_user(user)
    response = Response({'access': str(refresh.access_token)})
    set_refresh_cookie(response, refresh)
    return response


# --- Confirming the email ----------------------------------------------------------------

ALREADY_CONFIRMED = 'Tu correo ya estaba confirmado.'
OTHER_ACCOUNT = (
    'Este enlace es de otra cuenta. Cierra sesión y entra con la cuenta que quieres confirmar.'
)


class ConfirmEmailThrottle(PerIPThrottle):
    scope = 'email_confirm'


class ConfirmEmailResendThrottle(PerUserThrottle):
    scope = 'email_confirm_resend'


class ConfirmEmailResendDailyThrottle(PerUserThrottle):
    """The address isn't confirmed yet, so it may not be theirs: a daily cap too."""

    scope = 'email_confirm_resend_day'


@never_cache
@extend_schema(request=ConfirmEmailSerializer, responses=MessageSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([ConfirmEmailThrottle])
@parser_classes([JSONParser])
def confirm_email(request):
    """Needs the account's own session, and the page asks for a tap. Having the inbox is not
    enough: whoever controls a mistyped address (gmial.com) could confirm it and then take the
    account with a new password. A link scanner confirms nothing either."""
    data = request.data if isinstance(request.data, dict) else {}
    user = tokens.user_from_verification_link(data.get('token', ''))
    if user is None:
        return Response(
            {'error': 'Este enlace ya no sirve. Pide uno nuevo desde tu cuenta.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    # Saying it is another account's link reveals nothing: the link is signed and secret
    if user.pk != request.user.pk:
        return Response(
            {'error': OTHER_ACCOUNT, 'code': 'other_account'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    # The email again: it may have changed since the link was checked
    updated = User.objects.filter(pk=user.pk, email=user.email, email_verified_at=None).update(
        email_verified_at=timezone.now()
    )
    if not updated:
        return Response({'message': ALREADY_CONFIRMED})
    return Response({'message': '¡Listo! Tu correo está confirmado.'})


@extend_schema(request=None, responses=MessageSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([ConfirmEmailResendThrottle, ConfirmEmailResendDailyThrottle])
def confirm_email_resend(request):
    if request.user.email_verified_at is not None:
        return Response({'message': ALREADY_CONFIRMED})
    queue_verification(request.user)
    return Response({'message': f'Te enviamos un enlace nuevo a {request.user.email}.'})


# --- Correcting a mistyped email -----------------------------------------------------------

ALREADY_CONFIRMED_CHANGE = (
    'Tu correo ya está confirmado. Si necesitas cambiarlo, escríbenos por WhatsApp.'
)
WRONG_PASSWORD = 'Esa no es tu contraseña. Revísala e inténtalo de nuevo.'
SAME_EMAIL = 'Ese ya es tu correo. Si no te llega, toca «Enviarme el correo otra vez».'
EMAIL_OF_ANOTHER = 'Ese correo ya es de otra cuenta. Revisa cómo lo escribiste.'


class ChangeEmailThrottle(PerUserThrottle):
    scope = 'email_change'  # each try checks the password and may send an email


def email_in_use(email):
    return User.objects.filter(email__iexact=email).exists()


@never_cache
@extend_schema(request=ChangeEmailSerializer, responses=EmailChangedSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
# RegisterThrottle: each change emails a new address, like a sign-up, so they share the limit
# per visitor. New accounts can't send our emails to strangers, or ask which emails have an
# account, any faster than signing up.
@throttle_classes([ChangeEmailThrottle, ConfirmEmailResendDailyThrottle, RegisterThrottle])
@parser_classes([JSONParser])
def change_email(request):
    """Fixes a mistyped email (gmial.com) while it is unconfirmed. A confirmed email is the
    way back into the account, so moving it needs a person to check first (docs/soporte.md).
    The password is asked again: an open session on someone else's computer is not enough."""
    user = request.user
    if user.email_verified_at is not None:
        return Response({'error': ALREADY_CONFIRMED_CHANGE}, status=status.HTTP_400_BAD_REQUEST)
    serializer = ChangeEmailSerializer(data=request.data if isinstance(request.data, dict) else {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    # Not user.check_password: when Django upgrades a password hash it saves a new one, and a
    # new hash ends every session, this one too
    if not check_password(serializer.validated_data['password'], user.password):
        return Response({'password': [WRONG_PASSWORD]}, status=status.HTTP_400_BAD_REQUEST)

    email = serializer.validated_data['email']
    if email == user.email.lower():  # capital letters alone are the same inbox
        return Response({'email': [SAME_EMAIL]}, status=status.HTTP_400_BAD_REQUEST)
    if email_in_use(email):
        return Response({'email': [EMAIL_OF_ANOTHER]}, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            # Only if still unconfirmed: the old link may have been confirmed a moment ago,
            # and the new address must not inherit that. The old link dies (it carries the
            # old email).
            moved = User.objects.filter(pk=user.pk, email_verified_at=None).update(email=email)
    except IntegrityError:  # another account took it a moment ago
        return Response({'email': [EMAIL_OF_ANOTHER]}, status=status.HTTP_400_BAD_REQUEST)
    if not moved:
        return Response({'error': ALREADY_CONFIRMED_CHANGE}, status=status.HTTP_400_BAD_REQUEST)
    # Sent now, not queued: the task table would keep the old address
    send_email_changed_notice(user.email, user.first_name)
    queue_verification(user)
    return Response(
        {'email': email, 'message': f'Listo. Te enviamos un enlace a {email} para confirmarlo.'}
    )
