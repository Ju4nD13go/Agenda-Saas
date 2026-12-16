import datetime as dt

import pytest
from django.utils import timezone

from appointments.models import Appointment
from core.celery import app
from core.factories import ProfessionalFactory, ServiceFactory
from notifications.models import Notification
from notifications.tasks import send_reminder_1h, send_reminder_24h

pytestmark = pytest.mark.django_db


def test_scheduled_tasks_are_registered():
    app.loader.import_default_modules()

    assert {entry['task'] for entry in app.conf.beat_schedule.values()} <= set(app.tasks)


@pytest.mark.parametrize(
    ('task', 'hours', 'kind'),
    [(send_reminder_24h, 24, 'reminder_24h'), (send_reminder_1h, 1, 'reminder_1h')],
)
def test_reminder_is_sent_once(no_real_emails, task, hours, kind):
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

    task()
    task()

    assert no_real_emails.return_value.send.call_count == 1
    assert Notification.objects.get().type == kind
