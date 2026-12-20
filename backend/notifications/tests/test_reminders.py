import datetime as dt

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone

from appointments.models import Appointment
from core.factories import ProfessionalFactory, ServiceFactory
from notifications.models import Notification
from notifications.reminders import LOCK_ID, send_due_reminders

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(('hours', 'kind'), [(24, 'reminder_24h'), (1, 'reminder_1h')])
def test_reminder_is_sent_once_even_if_cron_runs_twice(mailoutbox, hours, kind):
    professional = ProfessionalFactory()
    start = timezone.now() + dt.timedelta(hours=hours, minutes=10)
    Appointment.objects.create(
        business=professional.business,
        professional=professional,
        service=ServiceFactory(business=professional.business),
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(hours=1),
    )

    call_command('send_reminders')
    call_command('send_reminders')

    assert len(mailoutbox) == 1
    assert Notification.objects.get().type == kind


def test_cancelled_appointments_get_no_reminder(mailoutbox):
    professional = ProfessionalFactory()
    start = timezone.now() + dt.timedelta(hours=24, minutes=10)
    Appointment.objects.create(
        business=professional.business,
        professional=professional,
        service=ServiceFactory(business=professional.business),
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(hours=1),
        status='cancelled',
    )
    call_command('send_reminders')
    assert mailoutbox == []


def make_confirmed(start):
    professional = ProfessionalFactory()
    return Appointment.objects.create(
        business=professional.business,
        professional=professional,
        service=ServiceFactory(business=professional.business),
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(hours=1),
        status='confirmed',
    )


def test_appointments_outside_the_window_wait_for_a_later_run(mailoutbox):
    make_confirmed(timezone.now() + dt.timedelta(hours=24, minutes=40))
    make_confirmed(timezone.now() + dt.timedelta(hours=2))

    call_command('send_reminders')

    assert mailoutbox == []


def test_a_second_run_does_nothing_while_the_first_is_still_working(mailoutbox):
    """Two overlapping cron runs must not send the same reminder twice."""
    make_confirmed(timezone.now() + dt.timedelta(hours=24, minutes=10))
    other = connection.copy()
    try:
        with other.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_lock(%s)', [LOCK_ID])  # the "first run"
            assert send_due_reminders(24) == 0
            cursor.execute('SELECT pg_advisory_unlock(%s)', [LOCK_ID])
    finally:
        other.close()

    assert mailoutbox == []
    assert send_due_reminders(24) == 1
