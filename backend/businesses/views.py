from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.tenancy import business_view, membership_of
from users.models import User

from .models import Membership, Professional, Service
from .serializers import BusinessSerializer, ProfessionalSerializer, ServiceSerializer

ALREADY_IN_A_BUSINESS = 'Ya perteneces a un negocio.'


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_business(request):
    # A professional their owner deactivated may open their own business
    if membership_of(request.user) is not None:
        return Response({'error': ALREADY_IN_A_BUSINESS}, status=status.HTTP_400_BAD_REQUEST)
    inactive = Membership.objects.filter(user=request.user).first()
    serializer = BusinessSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            if inactive is not None:
                # Only the row seen above: never one a parallel request just created
                Membership.objects.filter(pk=inactive.pk).delete()
            serializer.save()
    except IntegrityError:
        # Two requests at once: the first one created the business
        if membership_of(request.user) is None:
            raise
        return Response({'error': ALREADY_IN_A_BUSINESS}, status=status.HTTP_400_BAD_REQUEST)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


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


def add_professional(request, business):
    if not isinstance(request.data, dict):
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)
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
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        professional.is_active = False
        professional.save()
        return Response({'message': 'Profesional desactivado'}, status=status.HTTP_200_OK)
