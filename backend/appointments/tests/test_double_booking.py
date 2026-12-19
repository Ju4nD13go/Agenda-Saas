"""Two appointments of the same professional can never overlap (issue #6)."""

import datetime as dt
import importlib
import threading
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps
from django.db import IntegrityError, connection
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment
from appointments.services.availability import book
from core.factories import (
    BusinessFactory,
    ProfessionalFactory,
    ScheduleFactory,
    ServiceFactory,
    UserFactory,
)

BOGOTA = ZoneInfo('America/Bogota')


def make_shop():
    business = BusinessFactory()
    service = ServiceFactory(business=business, duration_minutes=60)
    pedro = ProfessionalFactory(business=business, user=UserFactory(first_name='Pedro'))
    pedro.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=7)
    ScheduleFactory(
        professional=pedro, day_of_week=day.weekday(), start_time=dt.time(9), end_time=dt.time(18)
    )
    return business, service, pedro, day


def at(day, hour, minute=0):
    return dt.datetime.combine(day, dt.time(hour, minute), tzinfo=BOGOTA)


def appointment(professional, service, start, status='confirmed'):
    return Appointment(
        business=professional.business,
        professional=professional,
        service=service,
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(minutes=60),
        price=service.price,
        duration_minutes=60,
        status=status,
    )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('flow', ['public', 'manual'])
def test_two_bookings_of_the_same_time_at_once_leave_one_appointment(flow):
    business, service, pedro, day = make_shop()
    if flow == 'public':
        url = reverse('create_appointment', kwargs={'business_slug': business.slug})
    else:
        url = reverse('manual_appointment')
    payload = {
        'professional_id': pedro.pk,
        'service_id': service.pk,
        'start_datetime': at(day, 10).isoformat(),
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
    }
    start_together = threading.Barrier(2)
    answers = []

    def client_books():
        try:
            client = APIClient()
            if flow == 'manual':
                client.force_authenticate(business.owner)
            start_together.wait()
            answers.append(client.post(url, payload, format='json'))
        finally:
            connection.close()

    clients = [threading.Thread(target=client_books) for _ in range(2)]
    for thread in clients:
        thread.start()
    for thread in clients:
        thread.join()

    assert sorted(answer.status_code for answer in answers) == [201, 400]
    refused = next(answer for answer in answers if answer.status_code == 400)
    assert refused.data['error'] == 'Esa hora ya no está disponible. Elige otra hora.'
    assert Appointment.objects.count() == 1


@pytest.mark.django_db
class TestDatabaseRule:
    """The database refuses overlaps even if some code skips the booking rules."""

    def test_overlap_is_refused(self):
        _, service, pedro, day = make_shop()
        appointment(pedro, service, at(day, 10)).save()
        with pytest.raises(IntegrityError):
            appointment(pedro, service, at(day, 10, 30)).save()

    def test_back_to_back_is_allowed(self):
        _, service, pedro, day = make_shop()
        appointment(pedro, service, at(day, 10)).save()
        appointment(pedro, service, at(day, 11)).save()

    def test_cancelled_or_finished_appointments_do_not_block(self):
        _, service, pedro, day = make_shop()
        for status in ('cancelled', 'no_show', 'completed'):
            appointment(pedro, service, at(day, 10), status=status).save()
        appointment(pedro, service, at(day, 10)).save()

    def test_other_professional_at_the_same_time_is_allowed(self):
        business, service, pedro, day = make_shop()
        camilo = ProfessionalFactory(business=business)
        appointment(pedro, service, at(day, 10)).save()
        appointment(camilo, service, at(day, 10)).save()


@pytest.mark.django_db
def test_reactivating_a_cancelled_appointment_over_a_taken_time_is_a_clear_error():
    business, service, pedro, day = make_shop()
    cancelled = appointment(pedro, service, at(day, 10), status='cancelled')
    cancelled.save()
    appointment(pedro, service, at(day, 10)).save()
    owner = APIClient()
    owner.force_authenticate(business.owner)

    response = owner.put(f'/api/appointments/panel/{cancelled.pk}/', {'status': 'confirmed'})
    assert response.status_code == 400
    assert response.data['error'] == 'Esa hora ya no está disponible. Elige otra hora.'
    cancelled.refresh_from_db()
    assert cancelled.status == 'cancelled'


@pytest.mark.django_db
def test_other_database_errors_are_not_disguised_as_a_taken_time(monkeypatch):
    """Only the overlap rule means 'taken'; any other error must stay visible as a bug."""
    business, service, pedro, day = make_shop()

    def broken_create(**kwargs):
        raise IntegrityError('null value in column "price"')

    monkeypatch.setattr(Appointment.objects, 'create', broken_create)
    with pytest.raises(IntegrityError):
        book(pedro, service, at(day, 10), client_name='Carlos Ruiz', client_phone='300')


@pytest.mark.django_db
def test_migration_stops_and_names_overlapping_appointments():
    """Data from before the rule could overlap: the migration must say which, not fail blindly."""
    _, service, pedro, day = make_shop()
    with connection.cursor() as cursor:
        cursor.execute(
            'ALTER TABLE appointments_appointment '
            'DROP CONSTRAINT no_overlapping_active_appointments'
        )
    first = appointment(pedro, service, at(day, 10))
    first.save()
    second = appointment(pedro, service, at(day, 10, 30))
    second.save()

    migration = importlib.import_module('appointments.migrations.0004_no_overlapping_appointments')
    editor = SimpleNamespace(connection=connection)
    with pytest.raises(RuntimeError, match=f'ids {first.pk} y {second.pk}'):
        migration.stop_if_appointments_overlap(apps, editor)
