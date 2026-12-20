import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from businesses.models import Business, Professional, Service
from notifications.tasks import send_booking_confirmation

from .models import Appointment, Schedule
from .serializers import AppointmentSerializer, ScheduleSerializer, TimeBlockSerializer
from .services.availability import TAKEN, BookingError, book, free_slots, is_overlap

logger = logging.getLogger(__name__)


def notify_owner(appointment):
    """Queue the owner's email once the booking is committed, so the worker always finds it.
    A problem here only logs: the booking is already saved."""

    def enqueue():
        try:
            send_booking_confirmation.enqueue(appointment.pk)
        except Exception:
            logger.exception('Could not queue the confirmation for appointment %s', appointment.pk)

    transaction.on_commit(enqueue)


BAD_DATE = 'Revisa la fecha: debe tener el formato AAAA-MM-DD, por ejemplo 2027-01-15.'


def is_date(value):
    try:
        datetime.strptime(value, '%Y-%m-%d')
    except ValueError:
        return False
    return True


def parse_business_datetime(value, tz):
    """Parse an ISO 8601 string; a naive value is read as the business's local time."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def schedules(request, professional_id):
    try:
        business = Business.objects.get(owner=request.user)
        professional = business.professionals.get(pk=professional_id)
    except (Business.DoesNotExist, Professional.DoesNotExist):
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        all_schedules = professional.schedules.all().order_by('day_of_week')
        serializer = ScheduleSerializer(all_schedules, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = ScheduleSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(professional=professional)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def schedule_detail(request, professional_id, pk):
    try:
        business = Business.objects.get(owner=request.user)
        professional = business.professionals.get(pk=professional_id)
        schedule = professional.schedules.get(pk=pk)
    except (Business.DoesNotExist, Professional.DoesNotExist, Schedule.DoesNotExist):
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'PUT':
        serializer = ScheduleSerializer(schedule, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        schedule.delete()
        return Response({'message': 'Horario eliminado'}, status=status.HTTP_200_OK)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def time_blocks(request, professional_id):
    try:
        business = Business.objects.get(owner=request.user)
        professional = business.professionals.get(pk=professional_id)
    except (Business.DoesNotExist, Professional.DoesNotExist):
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        blocks = professional.time_blocks.filter(end_datetime__gte=timezone.now())
        serializer = TimeBlockSerializer(blocks, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = TimeBlockSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(professional=professional)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([AllowAny])
def available_slots(request, business_slug, professional_id, service_id):
    try:
        business = Business.objects.get(slug=business_slug, is_active=True)
        professional = business.professionals.get(pk=professional_id, is_active=True)
        service = business.services.get(pk=service_id, is_active=True)
    except (Business.DoesNotExist, Professional.DoesNotExist, Service.DoesNotExist):
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    date_str = request.query_params.get('date')
    if not date_str:
        return Response(
            {'error': 'Debes enviar el parámetro date (YYYY-MM-DD)'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    business_tz = ZoneInfo(business.timezone)

    try:
        selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return Response(
            {'error': 'Formato de fecha inválido. Usa YYYY-MM-DD'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # No permitir fechas pasadas
    if selected_date < timezone.now().astimezone(business_tz).date():
        return Response(
            {'error': 'No puedes consultar disponibilidad en fechas pasadas'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    slots = free_slots(professional, service, selected_date)
    return Response(
        {
            'date': date_str,
            'slots': [slot.astimezone(business_tz).strftime('%H:%M') for slot in slots],
        }
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def public_business(request, business_slug):
    try:
        business = Business.objects.get(slug=business_slug, is_active=True)
    except Business.DoesNotExist:
        return Response({'error': 'Negocio no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    from businesses.serializers import (
        BusinessSerializer,
        PublicProfessionalSerializer,
        ServiceSerializer,
    )

    data = {
        'business': BusinessSerializer(business).data,
        'services': ServiceSerializer(business.services.filter(is_active=True), many=True).data,
        'professionals': PublicProfessionalSerializer(
            business.professionals.filter(is_active=True)
            .select_related('user')
            .prefetch_related('services'),
            many=True,
        ).data,
    }
    return Response(data)


@api_view(['POST'])
@permission_classes([AllowAny])
def create_appointment(request, business_slug):
    try:
        business = Business.objects.get(slug=business_slug, is_active=True)
    except Business.DoesNotExist:
        return Response({'error': 'Negocio no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    professional_id = request.data.get('professional_id')
    service_id = request.data.get('service_id')
    start_datetime_str = request.data.get('start_datetime')
    client_name = request.data.get('client_name')
    client_phone = request.data.get('client_phone')

    if not all([professional_id, service_id, start_datetime_str, client_name, client_phone]):
        return Response(
            {
                'error': 'Faltan campos obligatorios: professional_id, service_id, start_datetime, client_name, client_phone'
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        professional = business.professionals.get(pk=professional_id, is_active=True)
        service = business.services.get(pk=service_id, is_active=True)
    except (Professional.DoesNotExist, Service.DoesNotExist):
        return Response(
            {'error': 'Profesional o servicio no encontrado'}, status=status.HTTP_404_NOT_FOUND
        )

    try:
        start_datetime = parse_business_datetime(start_datetime_str, ZoneInfo(business.timezone))
    except (TypeError, ValueError):
        return Response(
            {'error': 'Formato de fecha invalido. Usa ISO 8601: YYYY-MM-DDTHH:MM:SS'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        appointment = book(
            professional,
            service,
            start_datetime,
            client_name=client_name,
            client_phone=client_phone,
            status='confirmed',
        )
    except BookingError as error:
        return Response({'error': str(error)}, status=status.HTTP_400_BAD_REQUEST)

    notify_owner(appointment)

    serializer = AppointmentSerializer(appointment)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def appointment_list(request):
    try:
        business = Business.objects.get(owner=request.user)
    except Business.DoesNotExist:
        return Response(
            {'error': 'No tienes un negocio registrado'}, status=status.HTTP_404_NOT_FOUND
        )

    date_str = request.query_params.get('date')
    status_filter = request.query_params.get('status')

    appointments = business.appointments.all().order_by('start_datetime')

    if date_str:
        if not is_date(date_str):
            return Response({'error': BAD_DATE}, status=status.HTTP_400_BAD_REQUEST)
        appointments = appointments.filter(start_datetime__date=date_str)

    if status_filter:
        appointments = appointments.filter(status=status_filter)

    serializer = AppointmentSerializer(appointments, many=True)
    return Response(serializer.data)


@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def appointment_detail(request, pk):
    try:
        business = Business.objects.get(owner=request.user)
        appointment = business.appointments.get(pk=pk)
    except (Business.DoesNotExist, Appointment.DoesNotExist):
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = AppointmentSerializer(appointment)
        return Response(serializer.data)

    elif request.method == 'PUT':
        new_status = request.data.get('status')
        notes = request.data.get('notes')

        if new_status:
            valid_statuses = ['pending', 'confirmed', 'completed', 'cancelled', 'no_show']
            if new_status not in valid_statuses:
                return Response(
                    {'error': f'Estado inválido. Opciones: {valid_statuses}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            appointment.status = new_status

        if notes is not None:
            appointment.notes = notes

        try:
            with transaction.atomic():
                appointment.save()
        except IntegrityError as error:
            # Reactivating a cancelled appointment whose time was taken meanwhile
            if not is_overlap(error):
                raise
            return Response({'error': TAKEN}, status=status.HTTP_400_BAD_REQUEST)
        serializer = AppointmentSerializer(appointment)
        return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def manual_appointment(request):
    try:
        business = Business.objects.get(owner=request.user)
    except Business.DoesNotExist:
        return Response(
            {'error': 'No tienes un negocio registrado'}, status=status.HTTP_404_NOT_FOUND
        )

    professional_id = request.data.get('professional_id')
    service_id = request.data.get('service_id')
    start_datetime_str = request.data.get('start_datetime')
    client_name = request.data.get('client_name')
    client_phone = request.data.get('client_phone')

    if not all([professional_id, service_id, start_datetime_str, client_name, client_phone]):
        return Response({'error': 'Faltan campos obligatorios'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        professional = business.professionals.get(pk=professional_id, is_active=True)
        service = business.services.get(pk=service_id, is_active=True)
    except (Professional.DoesNotExist, Service.DoesNotExist):
        return Response(
            {'error': 'Profesional o servicio no encontrado'}, status=status.HTTP_404_NOT_FOUND
        )

    try:
        start_datetime = parse_business_datetime(start_datetime_str, ZoneInfo(business.timezone))
    except (TypeError, ValueError):
        return Response(
            {'error': 'Formato de fecha inválido. Usa ISO 8601: YYYY-MM-DDTHH:MM:SS'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        appointment = book(
            professional,
            service,
            start_datetime,
            client_name=client_name,
            client_phone=client_phone,
            status='confirmed',
            notes=request.data.get('notes', ''),
        )
    except BookingError as error:
        return Response({'error': str(error)}, status=status.HTTP_400_BAD_REQUEST)

    notify_owner(appointment)

    serializer = AppointmentSerializer(appointment)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def reports(request):
    try:
        business = Business.objects.get(owner=request.user)
    except Business.DoesNotExist:
        return Response(
            {'error': 'No tienes un negocio registrado'}, status=status.HTTP_404_NOT_FOUND
        )

    date_from = request.query_params.get('date_from')
    date_to = request.query_params.get('date_to')

    appointments = business.appointments.all()

    if not all(is_date(value) for value in (date_from, date_to) if value):
        return Response({'error': BAD_DATE}, status=status.HTTP_400_BAD_REQUEST)
    if date_from:
        appointments = appointments.filter(start_datetime__date__gte=date_from)
    if date_to:
        appointments = appointments.filter(start_datetime__date__lte=date_to)

    total = appointments.count()
    completed = appointments.filter(status='completed').count()
    cancelled = appointments.filter(status='cancelled').count()
    no_show = appointments.filter(status='no_show').count()
    confirmed = appointments.filter(status='confirmed').count()

    from django.db.models import Count, Sum

    top_services = (
        appointments.values('service__name').annotate(total=Count('id')).order_by('-total')[:5]
    )

    top_professionals = (
        appointments.values('professional__user__first_name', 'professional__user__last_name')
        .annotate(total=Count('id'))
        .order_by('-total')[:5]
    )

    total_revenue = (
        appointments.filter(status='completed').aggregate(revenue=Sum('price'))['revenue'] or 0
    )

    return Response(
        {
            'summary': {
                'total': total,
                'completed': completed,
                'cancelled': cancelled,
                'no_show': no_show,
                'confirmed': confirmed,
                'no_show_rate': round((no_show / total * 100), 1) if total > 0 else 0,
                'completion_rate': round((completed / total * 100), 1) if total > 0 else 0,
            },
            'revenue': {
                'total': float(total_revenue),
                'currency': business.currency,
            },
            'top_services': list(top_services),
            'top_professionals': list(top_professionals),
        }
    )
