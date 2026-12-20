from datetime import timedelta

from django.db import connection
from django.utils import timezone

from appointments.models import Appointment

from .services import send_reminder

# Each run looks this far ahead, so running every 15 minutes leaves no gaps
WINDOW = timedelta(minutes=30)

# Only one run at a time: two overlapping runs would both send the same reminder
LOCK_ID = 726_001


def send_due_reminders(hours_before):
    """Remind about confirmed appointments starting in about `hours_before` hours.

    Safe to run again: an appointment that already got this reminder is skipped, and if
    another run is still working this one does nothing. A failed email is tried again on the
    next run while the appointment is still in the window.
    """
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)', [LOCK_ID])
        if not cursor.fetchone()[0]:
            return 0
        try:
            return _send(hours_before)
        finally:
            cursor.execute('SELECT pg_advisory_unlock(%s)', [LOCK_ID])


def _send(hours_before):
    kind = 'reminder_24h' if hours_before == 24 else 'reminder_1h'
    start = timezone.now() + timedelta(hours=hours_before)
    appointments = Appointment.objects.filter(
        start_datetime__gte=start, start_datetime__lt=start + WINDOW, status='confirmed'
    ).exclude(notifications__type=kind, notifications__status='sent')
    appointments = appointments.select_related('business__owner', 'service', 'professional__user')

    return sum(
        send_reminder(appointment, hours_before=hours_before) for appointment in appointments
    )
