"""The owner's email goes through a task stored in PostgreSQL and run by the worker."""

import datetime as dt

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from django_tasks_db.models import DBTaskResult
from rest_framework.test import APIClient

from appointments.models import Appointment
from core.factories import ProfessionalFactory, ScheduleFactory, ServiceFactory
from notifications.tasks import send_booking_confirmation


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


@pytest.mark.django_db
def test_manual_appointment_also_emails_the_owner(mailoutbox, django_capture_on_commit_callbacks):
    professional = ProfessionalFactory()
    service = ServiceFactory(business=professional.business)
    professional.services.add(service)
    tomorrow = timezone.localdate() + dt.timedelta(days=1)
    ScheduleFactory(professional=professional, day_of_week=tomorrow.weekday())
    client = APIClient()
    client.force_authenticate(professional.business.owner)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse('manual_appointment'),
            {
                'professional_id': professional.pk,
                'service_id': service.pk,
                'start_datetime': f'{tomorrow.isoformat()}T10:00:00',
                'client_name': 'Carlos Ruiz',
                'client_phone': '3001234567',
            },
            format='json',
        )

    assert response.status_code == 201
    assert len(mailoutbox) == 1


@pytest.mark.django_db
def test_the_task_skips_deleted_or_already_notified_appointments(mailoutbox):
    send_booking_confirmation.call(999_999)  # deleted after it was queued
    professional = ProfessionalFactory()
    start = timezone.now() + dt.timedelta(days=1)
    appointment = Appointment.objects.create(
        business=professional.business,
        professional=professional,
        service=ServiceFactory(business=professional.business),
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(hours=1),
    )
    send_booking_confirmation.call(appointment.pk)
    send_booking_confirmation.call(appointment.pk)  # the worker ran it twice

    assert len(mailoutbox) == 1


def test_deploy_check_warns_when_emails_would_only_print(settings):
    from notifications.checks import email_really_goes_out

    settings.RESEND_API_KEY = ''
    assert [e.id for e in email_really_goes_out(None)] == ['notifications.E001']
    settings.RESEND_API_KEY = 're_test'
    assert email_really_goes_out(None) == []
