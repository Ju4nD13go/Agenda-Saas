"""The owner's email goes through a task stored in PostgreSQL and run by the worker."""

import datetime as dt

import pytest
from django.core.management import call_command
from django.utils import timezone
from django_tasks_db.models import DBTaskResult

from core.factories import ProfessionalFactory, ScheduleFactory, ServiceFactory


@pytest.fixture
def shop():
    professional = ProfessionalFactory()
    service = ServiceFactory(business=professional.business)
    professional.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=1)
    ScheduleFactory(professional=professional, day_of_week=day.weekday())
    return professional, service, day


def book(api_client, professional, service, day):
    return api_client.post(
        f'/api/appointments/public/{professional.business.slug}/book/',
        {
            'professional_id': professional.pk,
            'service_id': service.pk,
            'start_datetime': f'{day.isoformat()}T10:00:00',
            'client_name': 'Carlos Ruiz',
            'client_phone': '3001234567',
        },
        format='json',
    )


@pytest.mark.django_db(transaction=True)
def test_booking_queues_the_email_and_the_worker_sends_it(api_client, shop, settings, mailoutbox):
    settings.TASKS = {'default': {'BACKEND': 'django_tasks_db.DatabaseBackend'}}
    professional, service, day = shop

    assert book(api_client, professional, service, day).status_code == 201
    assert mailoutbox == []  # the visitor doesn't wait for the email
    assert DBTaskResult.objects.count() == 1

    call_command('db_worker', batch=True, no_startup_delay=True, verbosity=0)

    assert len(mailoutbox) == 1
    assert 'Carlos Ruiz' in mailoutbox[0].subject


@pytest.mark.django_db
def test_booking_works_even_if_the_email_cannot_be_queued(api_client, shop, monkeypatch):
    class BrokenQueue:
        def enqueue(self, *args, **kwargs):
            raise RuntimeError('cola caída')

    monkeypatch.setattr('appointments.views.send_booking_confirmation', BrokenQueue())
    professional, service, day = shop
    assert book(api_client, professional, service, day).status_code == 201
