from datetime import timedelta

from django.utils import timezone

from appointments.models import Appointment

from .services import send_reminder

# Each run looks this far ahead, so running every 15 minutes leaves no gaps
WINDOW = timedelta(minutes=30)


def send_due_reminders(hours_before):
    """Remind about confirmed appointments starting in about `hours_before` hours.

    Safe to run again: an appointment that already got this reminder is skipped.
    """
    kind = 'reminder_24h' if hours_before == 24 else 'reminder_1h'
    start = timezone.now() + timedelta(hours=hours_before)
    appointments = Appointment.objects.filter(
        start_datetime__gte=start, start_datetime__lt=start + WINDOW, status='confirmed'
    ).exclude(notifications__type=kind, notifications__status='sent')

    return sum(
        send_reminder(appointment, hours_before=hours_before) for appointment in appointments
    )
