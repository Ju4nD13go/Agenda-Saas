import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    parser_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from businesses.models import Business, Professional, Service
from core.openapi import MessageSerializer
from core.parsers import JSONParser
from core.tenancy import agenda_of, business_view, professionals_of
from core.throttles import PerIPThrottle
from notifications.tasks import send_booking_confirmation

from .models import Appointment, Schedule
from .serializers import (
    DAY_TAKEN,
    AppointmentChangeSerializer,
    AppointmentSerializer,
    BookingPageSerializer,
    BookingRequestSerializer,
    FreeSlotsSerializer,
    PanelBookingRequestSerializer,
    ReportSerializer,
    ScheduleSerializer,
    TimeBlockSerializer,
)
from .services.availability import (
    MAX_DAYS_AHEAD,
    TAKEN,
    BookingError,
    book,
    free_slots,
    is_overlap,
)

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


def date_param(name, description, required=False):
    return OpenApiParameter(name, OpenApiTypes.DATE, required=required, description=description)


def is_date(value):
    try:
        datetime.strptime(value, '%Y-%m-%d')
    except ValueError:
        return False
    return True


class PublicViewThrottle(PerIPThrottle):
    scope = 'public_view'  # the booking page and its free slots: reloads count, so generous


class BookingThrottle(PerIPThrottle):
    scope = 'booking'  # public bookings; Turnstile joins it in week 6


BAD_BODY = 'Revisa los datos de la reserva.'


def read_booking(request, business, serializer_class):
    """(data, None) for a well-formed booking, or (None, a 400 answer) saying what to fix."""
    if not isinstance(request.data, dict):
        return None, Response({'error': BAD_BODY}, status=status.HTTP_400_BAD_REQUEST)
    serializer = serializer_class(data=request.data, context={'tz': ZoneInfo(business.timezone)})
    if not serializer.is_valid():
        return None, Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    return serializer.validated_data, None


@extend_schema(methods=['GET'], responses=ScheduleSerializer(many=True))
@extend_schema(methods=['POST'], request=ScheduleSerializer, responses={201: ScheduleSerializer})
@extend_schema(
    methods=['PUT'],
    request=ScheduleSerializer(many=True),
    responses=ScheduleSerializer(many=True),
    description='Replaces the whole week: the days left out are closed.',
    # The one-day PUT (schedules/{id}/) already has the default name
    operation_id='appointments_professionals_schedules_week_update',
)
@api_view(['GET', 'POST', 'PUT'])
# JSON only: an empty form would read as an empty week and close every day by mistake
@parser_classes([JSONParser])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('GET',))
def schedules(request, professional_id):
    try:
        professional = professionals_of(request).get(pk=professional_id)
    except Professional.DoesNotExist:
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        all_schedules = professional.schedules.all().order_by('day_of_week')
        serializer = ScheduleSerializer(all_schedules, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = ScheduleSerializer(data=request.data, context={'professional': professional})
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        if not save_one_day(serializer, professional=professional):
            return Response({'day_of_week': [DAY_TAKEN]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    elif request.method == 'PUT':
        return replace_week(professional, request.data)


ONE_ROW_PER_DAY = 'Cada día puede aparecer una sola vez.'


def save_one_day(serializer, **extra):
    """False if another request took that day a moment ago (the database keeps one row per
    day): the same answer as the check before saving, instead of a 500."""
    try:
        with transaction.atomic():
            serializer.save(**extra)
    except IntegrityError:
        return False
    return True


def replace_week(professional, data):
    """The whole week at once, so saving it twice (a phone that lost the answer) never
    duplicates a day: what is sent is exactly the week."""
    serializer = ScheduleSerializer(data=data, many=True, max_length=7)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    days = [day['day_of_week'] for day in serializer.validated_data]
    if len(days) != len(set(days)):
        return Response({'error': ONE_ROW_PER_DAY}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        # Two saves at the same time wait for each other instead of clashing on a day
        # no_key: it still waits for a booking being made (book() takes the same lock), but
        # doesn't stop rows that only point to the professional, like a time block
        Professional.objects.select_for_update(no_key=True).get(pk=professional.pk)
        professional.schedules.all().delete()
        serializer.save(professional=professional)
    week = professional.schedules.order_by('day_of_week')
    return Response(ScheduleSerializer(week, many=True).data)


@extend_schema(
    methods=['PUT'], request=ScheduleSerializer(partial=True), responses=ScheduleSerializer
)
@extend_schema(methods=['DELETE'], responses={200: MessageSerializer})
@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
@business_view()
def schedule_detail(request, professional_id, pk):
    try:
        professional = professionals_of(request).get(pk=professional_id)
        schedule = professional.schedules.get(pk=pk)
    except (Professional.DoesNotExist, Schedule.DoesNotExist):
        return Response({'error': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'PUT':
        serializer = ScheduleSerializer(
            schedule, data=request.data, partial=True, context={'professional': professional}
        )
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        if not save_one_day(serializer):
            return Response({'day_of_week': [DAY_TAKEN]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.data)

    elif request.method == 'DELETE':
        schedule.delete()
        return Response({'message': 'Horario eliminado'}, status=status.HTTP_200_OK)


@extend_schema(methods=['GET'], responses=TimeBlockSerializer(many=True))
@extend_schema(methods=['POST'], request=TimeBlockSerializer, responses={201: TimeBlockSerializer})
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('GET', 'POST'))
def time_blocks(request, professional_id):
    try:
        professional = professionals_of(request).get(pk=professional_id)
    except Professional.DoesNotExist:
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


@extend_schema(
    parameters=[date_param('date', 'The day to book, in the business time zone.', True)],
    responses=FreeSlotsSerializer,
)
@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([PublicViewThrottle])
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
    today = timezone.now().astimezone(business_tz).date()
    if selected_date < today:
        return Response(
            {'error': 'No puedes consultar disponibilidad en fechas pasadas'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    # Same horizon as booking; a date like 9999-12-31 would also overflow the time arithmetic
    if selected_date > today + timedelta(days=MAX_DAYS_AHEAD):
        return Response(
            {'error': 'Solo se puede reservar hasta un año adelante.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    slots = free_slots(professional, service, selected_date)
    return Response(
        {
            'date': date_str,
            'slots': [slot.astimezone(business_tz).strftime('%H:%M') for slot in slots],
        }
    )


@extend_schema(responses=BookingPageSerializer)
@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([PublicViewThrottle])
def public_business(request, business_slug):
    try:
        business = Business.objects.get(slug=business_slug, is_active=True)
    except Business.DoesNotExist:
        return Response({'error': 'Negocio no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    # The same serializer that describes this answer in openapi.yaml, so the two never drift
    page = BookingPageSerializer(
        {
            'business': business,
            'services': business.services.filter(is_active=True),
            'professionals': business.professionals.filter(is_active=True)
            .select_related('user')
            .prefetch_related('services'),
        }
    )
    return Response(page.data)


@extend_schema(request=BookingRequestSerializer, responses={201: AppointmentSerializer})
@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([BookingThrottle])
def create_appointment(request, business_slug):
    try:
        business = Business.objects.get(slug=business_slug, is_active=True)
    except Business.DoesNotExist:
        return Response({'error': 'Negocio no encontrado'}, status=status.HTTP_404_NOT_FOUND)

    data, problem = read_booking(request, business, BookingRequestSerializer)
    if problem:
        return problem

    try:
        professional = business.professionals.get(pk=data['professional_id'], is_active=True)
        service = business.services.get(pk=data['service_id'], is_active=True)
    except (Professional.DoesNotExist, Service.DoesNotExist):
        return Response(
            {'error': 'Profesional o servicio no encontrado'}, status=status.HTTP_404_NOT_FOUND
        )

    try:
        appointment = book(
            professional,
            service,
            data['start_datetime'],
            client_name=data['client_name'],
            client_phone=data['client_phone'],
            status='confirmed',
        )
    except BookingError as error:
        return Response({'error': str(error)}, status=status.HTTP_400_BAD_REQUEST)

    notify_owner(appointment)

    serializer = AppointmentSerializer(appointment)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@extend_schema(
    parameters=[
        date_param('date', 'Only this day.'),
        OpenApiParameter('status', enum=[key for key, _ in Appointment.STATUS_CHOICES]),
    ],
    responses=AppointmentSerializer(many=True),
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('GET',))
def appointment_list(request):

    date_str = request.query_params.get('date')
    status_filter = request.query_params.get('status')

    appointments = agenda_of(request).order_by('start_datetime')

    if date_str:
        if not is_date(date_str):
            return Response({'error': BAD_DATE}, status=status.HTTP_400_BAD_REQUEST)
        appointments = appointments.filter(start_datetime__date=date_str)

    if status_filter:
        appointments = appointments.filter(status=status_filter)

    serializer = AppointmentSerializer(appointments, many=True)
    return Response(serializer.data)


@extend_schema(request=AppointmentChangeSerializer, responses=AppointmentSerializer)
@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('GET', 'PUT'))
def appointment_detail(request, pk):
    try:
        appointment = agenda_of(request).get(pk=pk)
    except Appointment.DoesNotExist:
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


@extend_schema(request=PanelBookingRequestSerializer, responses={201: AppointmentSerializer})
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@business_view(staff_can=('POST',))
def manual_appointment(request):
    business = request.business

    data, problem = read_booking(request, business, PanelBookingRequestSerializer)
    if problem:
        return problem

    try:
        professional = professionals_of(request).get(pk=data['professional_id'], is_active=True)
        service = business.services.get(pk=data['service_id'], is_active=True)
    except (Professional.DoesNotExist, Service.DoesNotExist):
        return Response(
            {'error': 'Profesional o servicio no encontrado'}, status=status.HTTP_404_NOT_FOUND
        )

    try:
        appointment = book(
            professional,
            service,
            data['start_datetime'],
            client_name=data['client_name'],
            client_phone=data['client_phone'],
            status='confirmed',
            notes=data.get('notes', ''),
        )
    except BookingError as error:
        return Response({'error': str(error)}, status=status.HTTP_400_BAD_REQUEST)

    notify_owner(appointment)

    serializer = AppointmentSerializer(appointment)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@extend_schema(
    parameters=[
        date_param('date_from', 'From this day.'),
        date_param('date_to', 'Until this day.'),
    ],
    responses=ReportSerializer,
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
@business_view()
def reports(request):

    date_from = request.query_params.get('date_from')
    date_to = request.query_params.get('date_to')

    appointments = request.business.appointments.all()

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
                'currency': request.business.currency,
            },
            'top_services': list(top_services),
            'top_professionals': list(top_professionals),
        }
    )
