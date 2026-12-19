from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.models import User

from .models import Business, Professional, Service
from .serializers import BusinessSerializer, ProfessionalSerializer, ServiceSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_business(request):
    serializer = BusinessSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def my_business(request):
    try:
        business = Business.objects.get(owner=request.user)
    except Business.DoesNotExist:
        return Response(
            {'error': 'No tienes un negocio registrado'}, status=status.HTTP_404_NOT_FOUND
        )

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
def services(request):
    try:
        business = Business.objects.get(owner=request.user)
    except Business.DoesNotExist:
        return Response(
            {'error': 'No tienes un negocio registrado'}, status=status.HTTP_404_NOT_FOUND
        )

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
def service_detail(request, pk):
    try:
        business = Business.objects.get(owner=request.user)
        service = business.services.get(pk=pk)
    except (Business.DoesNotExist, Service.DoesNotExist):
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
def professionals(request):
    try:
        business = Business.objects.get(owner=request.user)
    except Business.DoesNotExist:
        return Response(
            {'error': 'No tienes un negocio registrado'}, status=status.HTTP_404_NOT_FOUND
        )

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
    if existing is not None and existing.business_id == business.pk:
        return Response(
            {'error': 'Este profesional ya está en tu equipo'}, status=status.HTTP_400_BAD_REQUEST
        )
    if existing is not None:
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
    try:
        with transaction.atomic():
            professional = Professional.objects.create(
                business=business, user=user, **details.validated_data
            )
            professional.services.set(services)
    except IntegrityError:
        # Another business added the same person at the same moment
        return Response({'error': CANNOT_ADD}, status=status.HTTP_400_BAD_REQUEST)

    serializer = ProfessionalSerializer(professional, context={'business': business})
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def professional_detail(request, pk):
    try:
        business = Business.objects.get(owner=request.user)
        professional = business.professionals.get(pk=pk)
    except (Business.DoesNotExist, Professional.DoesNotExist):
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
