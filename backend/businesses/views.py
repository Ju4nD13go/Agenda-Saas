from django.db import IntegrityError, transaction
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    parser_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.exceptions import Throttled
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from core.openapi import ApiErrorSerializer, MessageSerializer
from core.parsers import JSONParser
from core.tenancy import business_view, membership_of
from core.throttles import PerIPThrottle
from users.emails import queue_verification
from users.models import User
from users.serializers import RegisterSerializer, SessionSerializer
from users.session import set_refresh_cookie
from users.views import RegisterThrottle

from . import invitations as invites
from .models import Membership, Professional, Service
from .serializers import (
    NAME_NEEDED,
    AddProfessionalSerializer,
    BusinessSerializer,
    InvitationAcceptSerializer,
    InvitationPageSerializer,
    InvitationSerializer,
    NewBusinessSerializer,
    ProfessionalSerializer,
    SentInvitationSerializer,
    ServiceSerializer,
)

ALREADY_IN_A_BUSINESS = 'Ya perteneces a un negocio.'


@extend_schema(request=NewBusinessSerializer, responses={201: BusinessSerializer})
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_business(request):
    # A professional their owner deactivated may open their own business
    if membership_of(request.user) is not None:
        return Response({'error': ALREADY_IN_A_BUSINESS}, status=status.HTTP_400_BAD_REQUEST)
    inactive = Membership.objects.filter(user=request.user).first()
    serializer = NewBusinessSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            if inactive is not None:
                # Only the row seen above: never one a parallel request just created
                Membership.objects.filter(pk=inactive.pk).delete()
            business = serializer.save()
    except IntegrityError:
        # Two requests at once: the first one created the business
        if membership_of(request.user) is None:
            raise
        return Response({'error': ALREADY_IN_A_BUSINESS}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BusinessSerializer(business).data, status=status.HTTP_201_CREATED)


@extend_schema(request=BusinessSerializer(partial=True), responses=BusinessSerializer)
@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('GET',))
def my_business(request):
    business = request.business

    if request.method == 'GET':
        serializer = BusinessSerializer(business)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = BusinessSerializer(business, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(methods=['GET'], responses=ServiceSerializer(many=True))
@extend_schema(methods=['POST'], request=ServiceSerializer, responses={201: ServiceSerializer})
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('GET',))
def services(request):
    business = request.business

    if request.method == 'GET':
        all_services = business.services.all()
        serializer = ServiceSerializer(all_services, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = ServiceSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(business=business)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    methods=['PUT'], request=ServiceSerializer(partial=True), responses=ServiceSerializer
)
@extend_schema(methods=['DELETE'], responses={200: MessageSerializer})  # deactivated, kept
@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
@business_view()
def service_detail(request, pk):
    try:
        service = request.business.services.get(pk=pk)
    except Service.DoesNotExist:
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'PUT':
        serializer = ServiceSerializer(service, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        service.is_active = False
        service.save()
        return Response({'message': 'Servicio desactivado'}, status=status.HTTP_200_OK)


@extend_schema(methods=['GET'], responses=ProfessionalSerializer(many=True))
@extend_schema(
    methods=['POST'],
    request=AddProfessionalSerializer,
    responses={200: ProfessionalSerializer, 201: ProfessionalSerializer},  # 200: came back
)
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
@business_view()
def professionals(request):
    business = request.business

    if request.method == 'GET':
        all_professionals = business.professionals.filter(is_active=True)
        serializer = ProfessionalSerializer(all_professionals, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        return add_professional(request, business)


# One answer for "no account" and "already on another team": an owner must not learn
# anything about other businesses' staff from this endpoint.
CANNOT_ADD = (
    'No pudimos agregar a esta persona. Revisa que el correo esté bien escrito, que ya '
    'tenga una cuenta en Agenda y que no trabaje en otro negocio.'
)


USE_INVITATION = 'Para sumar a otra persona, envíale una invitación.'


def add_professional(request, business):
    """Without an invitation only two people can be added: the owner themselves ("Yo también
    atiendo") and someone who already accepted once and was deactivated."""
    if not isinstance(request.data, dict):
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)
    email = str(request.data.get('email'))
    is_self = email.lower() == request.user.email.lower()
    if (
        not is_self
        and not business.professionals.filter(user__email__iexact=email, is_active=False).exists()
    ):
        return Response({'error': USE_INVITATION}, status=status.HTTP_400_BAD_REQUEST)
    try:
        user = User.objects.get_by_natural_key(str(request.data.get('email')))
    except User.DoesNotExist:
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)

    existing = Professional.objects.filter(user=user).first()
    if existing is not None and existing.business_id == business.pk and existing.is_active:
        return Response(
            {'error': 'Este profesional ya está en tu equipo'}, status=status.HTTP_400_BAD_REQUEST
        )
    if existing is not None and existing.business_id != business.pk:
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)
    membership = Membership.objects.filter(user=user).first()
    if membership is not None and membership.business_id != business.pk:
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)

    details = ProfessionalSerializer(
        data={
            'bio': request.data.get('bio', ''),
            'photo_url': request.data.get('photo_url', ''),
            'service_ids': request.data.get('service_ids', []),
        },
        context={'business': business},
        partial=True,
    )
    if not details.is_valid():
        return Response(details.errors, status=status.HTTP_400_BAD_REQUEST)

    services = details.validated_data.pop('services', [])
    if existing is not None:
        # Deactivated earlier: adding them again brings them back with their history
        for field, value in details.validated_data.items():
            setattr(existing, field, value)
        existing.is_active = True
        with transaction.atomic():
            existing.save()
            existing.services.set(services)
            Membership.objects.get_or_create(
                user=user, defaults={'business': business, 'role': Membership.STAFF}
            )
        serializer = ProfessionalSerializer(existing, context={'business': business})
        return Response(serializer.data, status=status.HTTP_200_OK)
    try:
        with transaction.atomic():
            professional = Professional.objects.create(
                business=business, user=user, **details.validated_data
            )
            professional.services.set(services)
            if membership is None:
                Membership.objects.create(user=user, business=business, role=Membership.STAFF)
    except IntegrityError:
        # Another business added the same person at the same moment
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)

    serializer = ProfessionalSerializer(professional, context={'business': business})
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@extend_schema(
    methods=['PUT'], request=ProfessionalSerializer(partial=True), responses=ProfessionalSerializer
)
@extend_schema(methods=['DELETE'], responses={200: MessageSerializer})  # deactivated, kept
@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
@business_view()
def professional_detail(request, pk):
    business = request.business
    try:
        professional = business.professionals.get(pk=pk)
    except Professional.DoesNotExist:
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'PUT':
        serializer = ProfessionalSerializer(
            professional, data=request.data, partial=True, context={'business': business}
        )
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        # Someone who left (say, to open their own business) can't be switched back on here:
        # their name would be on this booking page, with appointments they never see
        coming_back = serializer.validated_data.get('is_active') and not professional.is_active
        if (
            coming_back
            and not Membership.objects.filter(user=professional.user, business=business).exists()
        ):
            return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)

    elif request.method == 'DELETE':
        professional.is_active = False
        professional.save()
        return Response({'message': 'Profesional desactivado'}, status=status.HTTP_200_OK)


# --- Invitations: the owner's side -------------------------------------------------------


class InvitationSendThrottle(SimpleRateThrottle):
    """Each invitation is an email from our domain or a link that lets someone into the team:
    an owner can't make hundreds. Keep it for WhatsApp invitations too."""

    scope = 'invitations_sent'

    def get_cache_key(self, request, view):
        if request.method != 'POST':
            return None
        return self.cache_format % {'scope': self.scope, 'ident': request.user.pk}


CONFIRM_YOURS_FIRST = (
    'Para invitar por correo, primero confirma el tuyo. Mientras tanto, deja el correo en '
    'blanco y mándale el enlace por WhatsApp.'
)
RESEND_CONFIRM_YOURS_FIRST = (
    'Para enviar invitaciones por correo, primero confirma el tuyo. Mientras tanto, cancela '
    'esta invitación y crea otra sin correo para mandarla por WhatsApp.'
)


@extend_schema(methods=['GET'], responses=InvitationSerializer(many=True))
@extend_schema(
    methods=['POST'], request=InvitationSerializer, responses={201: SentInvitationSerializer}
)
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([InvitationSendThrottle])
@business_view()
def invitations(request):
    business = request.business
    if request.method == 'GET':
        pending = invites.waiting_invitations(business).order_by('-created_at')
        return Response(InvitationSerializer(pending, many=True).data)

    if not isinstance(request.data, dict):
        return Response({'name': [NAME_NEEDED]}, status=status.HTTP_400_BAD_REQUEST)
    serializer = InvitationSerializer(data=request.data, context={'business': business})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    # No email: the owner shares the link on WhatsApp and the person writes theirs when joining
    email = serializer.validated_data.get('email', '').lower()
    if not email.isascii():
        # Accounts can't use these letters, so the invitation could never be accepted
        return Response(
            {'email': ['Escribe el correo sin tildes ni letras especiales.']},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if email and request.user.email_verified_at is None:
        # Otherwise anyone could sign up and send emails from our domain to any address
        return Response({'email': [CONFIRM_YOURS_FIRST]}, status=status.HTTP_400_BAD_REQUEST)
    if email and business.professionals.filter(user__email__iexact=email, is_active=True).exists():
        return Response(
            {'error': 'Esta persona ya está en tu equipo.'}, status=status.HTTP_400_BAD_REQUEST
        )
    invitation, link = invites.invite(
        business,
        request.user,
        serializer.validated_data['name'],
        email,
        serializer.validated_data.get('services', []),
    )
    data = InvitationSerializer(invitation).data
    return Response({**data, 'link': link}, status=status.HTTP_201_CREATED)


ANSWERED = 'Esta invitación ya fue aceptada o cancelada.'


@extend_schema(responses={204: None})
@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
@business_view()
def invitation_detail(request, pk):
    if not invites.cancel(request.business, pk):
        return Response({'error': ANSWERED}, status=status.HTTP_404_NOT_FOUND)
    return Response(status=status.HTTP_204_NO_CONTENT)


# 400: the owner must confirm their email before sending invitations by email
@extend_schema(request=None, responses={200: SentInvitationSerializer, 400: ApiErrorSerializer})
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([InvitationSendThrottle])
@business_view()
def invitation_resend(request, pk):
    if (
        request.user.email_verified_at is None
        and request.business.invitations.filter(pk=pk).exclude(email='').exists()
    ):
        return Response({'error': RESEND_CONFIRM_YOURS_FIRST}, status=status.HTTP_400_BAD_REQUEST)
    invitation, link = invites.resend(request.business, pk)
    if invitation is None:
        return Response({'error': ANSWERED}, status=status.HTTP_404_NOT_FOUND)
    return Response({**InvitationSerializer(invitation).data, 'link': link})


# --- Invitations: the invited person's side (public, by token) ---------------------------


class InvitationViewThrottle(PerIPThrottle):
    scope = 'invitation_view'  # opening the link; reloads count, so it is generous


class InvitationAcceptThrottle(PerIPThrottle):
    scope = 'invitation_accept'  # creating accounts


def invalid_link(token):
    return Response({'error': invites.not_valid_message(token)}, status=status.HTTP_404_NOT_FOUND)


@never_cache
@extend_schema(responses=InvitationPageSerializer)
@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([InvitationViewThrottle])
def invitation_public(request, token):
    invitation = invites.find(token)
    if invitation is None:
        return invalid_link(token)
    email = invitation.email or None  # None: an open link, the person writes their own
    return Response(
        {
            'business_name': invitation.business.name,
            'invited_by': invitation.invited_by.first_name,
            'name': invitation.name,
            'email': email,
            'has_account': bool(email) and User.objects.filter(email__iexact=email).exists(),
        }
    )


class LinkUsed(Exception):
    pass


@never_cache
@extend_schema(
    request=InvitationAcceptSerializer,
    responses={
        200: MessageSerializer,  # joined with the account that is logged in
        201: SessionSerializer,  # a new account, already logged in
        403: ApiErrorSerializer,  # the invitation's email has an account: log in with it
    },
)
@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([InvitationAcceptThrottle])
@parser_classes([JSONParser])
def invitation_accept(request, token):
    invitation = invites.find(token)
    if invitation is None:
        return invalid_link(token)

    if invitation.email:
        account = User.objects.filter(email__iexact=invitation.email).first()
        # Joining a team with an existing account needs that account's own session
        if account is not None and (
            not request.user.is_authenticated or request.user.pk != account.pk
        ):
            return Response(
                {'error': f'Inicia sesión con {invitation.email} para aceptar la invitación.'},
                status=status.HTTP_403_FORBIDDEN,
            )
    else:
        # An open link (shared on WhatsApp): whoever is logged in joins with their account
        account = request.user if request.user.is_authenticated else None

    if account is not None:
        try:
            with transaction.atomic():
                joined = invites.accept(token, account)
        except invites.InvitationError as error:
            return Response({'error': str(error)}, status=status.HTTP_400_BAD_REQUEST)
        if joined is None:
            return invalid_link(token)
        return Response({'message': f'Listo, ya eres parte de {invitation.business.name}.'})

    if not invitation.email:
        # An open link creates accounts with any email, and says when one is taken: the same
        # limit as signing up, so it is not a faster way to ask which emails have accounts
        signups = RegisterThrottle()
        if not signups.allow_request(request, None):
            raise Throttled(wait=signups.wait())

    data = request.data if isinstance(request.data, dict) else {}
    if not str(data.get('first_name', '')).strip():
        return Response({'first_name': ['Escribe tu nombre.']}, status=status.HTTP_400_BAD_REQUEST)
    signup = RegisterSerializer(
        data={
            # With an open link the person writes their own email; it gets confirmed later
            'email': invitation.email or data.get('email'),
            'first_name': data.get('first_name'),
            'last_name': data.get('last_name', ''),
            'password': data.get('password'),
        }
    )
    if not signup.is_valid():
        return Response(signup.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            user = signup.save()
            if invites.accept(token, user) is None:
                raise LinkUsed
    except LinkUsed:
        return invalid_link(token)
    except invites.InvitationError as error:
        return Response({'error': str(error)}, status=status.HTTP_400_BAD_REQUEST)

    queue_verification(user)
    # Same session as logging in: access token in the body, refresh token in the cookie
    refresh = RefreshToken.for_user(user)
    response = Response({'access': str(refresh.access_token)}, status=status.HTTP_201_CREATED)
    set_refresh_cookie(response, refresh)
    return response
