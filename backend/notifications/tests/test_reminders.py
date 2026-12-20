import datetime as dt

import pytest
from django.core.management import call_command
from django.utils import timezone

from appointments.models import Appointment
from core.factories import ProfessionalFactory, ServiceFactory
from notifications.models import Notification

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
