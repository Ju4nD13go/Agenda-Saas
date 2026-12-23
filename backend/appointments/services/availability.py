"""The one place that decides when a professional can take an appointment.

Public booking, manual booking and the free-slot list all use these rules, so a slot shown to
a client can always be booked and nothing outside the rules can be booked by any route.

Arithmetic runs in UTC: adding minutes to a local time would be wrong on days when a zone
changes its clocks.
"""

import datetime as dt
from zoneinfo import ZoneInfo

from django.db import IntegrityError, OperationalError, connection, transaction
from django.utils import timezone

from appointments.models import ACTIVE_STATUSES, Appointment
from businesses.models import Professional
from core.formatting import format_time

TAKEN = 'Esa hora ya no está disponible. Elige otra hora.'
# Appointments start every 30 minutes from opening time, so no unusable gaps are left
SLOT_STEP = dt.timedelta(minutes=30)
MAX_DAYS_AHEAD = 365


class BookingError(ValueError):
    """A booking that breaks a rule; the message is shown to the person as is."""


def first_name(professional):
    return professional.user.first_name or 'Este profesional'


def offers(professional, service):
    return professional.services.filter(pk=service.pk, is_active=True).exists()


def _working_hours(professional, day, tz):
    """Opening and closing time in UTC for a local date, or None on a day off."""
    schedule = professional.schedules.filter(day_of_week=day.weekday(), is_working=True).first()
    if schedule is None:
        return None
    return (
        dt.datetime.combine(day, schedule.start_time, tzinfo=tz).astimezone(dt.UTC),
        dt.datetime.combine(day, schedule.end_time, tzinfo=tz).astimezone(dt.UTC),
    )


def _busy_periods(professional, start, end):
    """Active appointments and time blocks that overlap the given period."""
    overlapping = {'start_datetime__lt': end, 'end_datetime__gt': start}
    appointments = professional.appointments.filter(status__in=ACTIVE_STATUSES, **overlapping)
    blocks = professional.time_blocks.filter(**overlapping)
    return [(a.start_datetime, a.end_datetime) for a in appointments] + [
        (b.start_datetime, b.end_datetime) for b in blocks
    ]


def _overlaps(start, end, periods):
    return any(start < period_end and end > period_start for period_start, period_end in periods)


def validate_booking(professional, service, start):
    """Raise BookingError if the appointment breaks a rule; return its end time otherwise.

    Both objects must already belong to the same business: the views look them up through it.
    """
    tz = ZoneInfo(professional.business.timezone)
    try:
        start = start.astimezone(dt.UTC)
    except OverflowError:
        raise BookingError('Revisa la fecha: no parece correcta.') from None
    now = timezone.now()
    name = first_name(professional)

    if start <= now:
        raise BookingError('Esa hora ya pasó. Elige una hora más adelante.')
    if start > now + dt.timedelta(days=MAX_DAYS_AHEAD):
        raise BookingError('Solo se puede reservar hasta un año adelante.')
    if not offers(professional, service):
        raise BookingError(
            f'{name} no hace {service.name}. Elige otro profesional u otro servicio.'
        )

    hours = _working_hours(professional, start.astimezone(tz).date(), tz)
    if hours is None:
        raise BookingError(f'{name} no atiende ese día. Elige otro día.')
    opens, closes = hours
    end = start + dt.timedelta(minutes=service.duration_minutes)
    local_hours = (
        f'{name} atiende ese día de {format_time(opens.astimezone(tz))} '
        f'a {format_time(closes.astimezone(tz))}.'
    )
    if start < opens or start >= closes:
        raise BookingError(f'{local_hours} Elige una hora en ese horario.')
    if end > closes:
        raise BookingError(
            f'{local_hours} {service.name} dura {service.duration_minutes} minutos y no '
            'alcanzaría a terminar. Elige una hora más temprano.'
        )
    if (start - opens) % SLOT_STEP:
        raise BookingError(
            f'Las citas empiezan cada 30 minutos desde las {format_time(opens.astimezone(tz))}. '
            'Elige una de las horas de la lista.'
        )
    # Same words for a block and an appointment: clients don't need to know which one it is
    if _overlaps(start, end, _busy_periods(professional, start, end)):
        raise BookingError(TAKEN)
    return end


OVERLAP_CONSTRAINT = 'no_overlapping_active_appointments'
BUSY = 'Hay muchas reservas en este momento. Inténtalo de nuevo en unos segundos.'


def is_overlap(error):
    """True only when PostgreSQL refused the row because it overlaps another appointment."""
    diag = getattr(error.__cause__, 'diag', None)
    return getattr(diag, 'constraint_name', None) == OVERLAP_CONSTRAINT


def book(professional, service, start, **details):
    """Validate and create an appointment as one step; raise BookingError if it can't be booked.

    Cheap checks run first without waiting. Then the professional is locked, so simultaneous
    bookings for them wait in line and the second one sees the first. The database's
    exclusion constraint is the last safety net.
    """
    validate_booking(professional, service, start)
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL lock_timeout = '3s'")
            # NO KEY: doesn't make the owner wait while adding a schedule or a block
            Professional.objects.select_for_update(no_key=True).get(pk=professional.pk)
            end = validate_booking(professional, service, start)
            return Appointment.objects.create(
                business=professional.business,
                professional=professional,
                service=service,
                start_datetime=start,
                end_datetime=end,
                price=service.price,
                duration_minutes=service.duration_minutes,
                **details,
            )
    except IntegrityError as error:
        if is_overlap(error):
            raise BookingError(TAKEN) from None
        raise
    except OperationalError as error:
        if getattr(error.__cause__, 'pgcode', None) == '55P03':  # lock_not_available
            raise BookingError(BUSY) from None
        raise


def free_slots(professional, service, day):
    """Start times (UTC) on a local date where the appointment would pass validate_booking."""
    tz = ZoneInfo(professional.business.timezone)
    hours = _working_hours(professional, day, tz)
    if hours is None or not offers(professional, service):
        return []

    opens, closes = hours
    duration = dt.timedelta(minutes=service.duration_minutes)
    taken = _busy_periods(professional, opens, closes)
    now = timezone.now()

    slots = []
    start = opens
    while start + duration <= closes:
        if start > now and not _overlaps(start, start + duration, taken):
            slots.append(start)
        start += SLOT_STEP
    return slots
