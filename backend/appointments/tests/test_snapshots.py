"""An appointment keeps the price and duration it was booked with (issue #7)."""

import datetime as dt
import importlib
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment
from core.factories import BusinessFactory, ProfessionalFactory, ScheduleFactory, ServiceFactory

pytestmark = pytest.mark.django_db

BOGOTA = ZoneInfo('America/Bogota')


@pytest.fixture
def shop():
    business = BusinessFactory()
    service = ServiceFactory(business=business, duration_minutes=60, price=Decimal('25000'))
    pedro = ProfessionalFactory(business=business)
    pedro.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=7)
    ScheduleFactory(
        professional=pedro, day_of_week=day.weekday(), start_time=dt.time(9), end_time=dt.time(18)
    )
    owner = APIClient()
    owner.force_authenticate(business.owner)
    return business, service, pedro, day, owner


def book(client, url, pedro, service, day):
    start = dt.datetime.combine(day, dt.time(10), tzinfo=BOGOTA)
    payload = {
        'professional_id': pedro.pk,
        'service_id': service.pk,
        'start_datetime': start.isoformat(),
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
    }
    response = client.post(url, payload, format='json')
    assert response.status_code == 201
    return Appointment.objects.get(pk=response.data['id'])


@pytest.mark.parametrize('flow', ['public', 'manual'])
def test_booking_keeps_price_and_duration(flow, shop):
    business, service, pedro, day, owner = shop
    if flow == 'public':
        url = reverse('create_appointment', kwargs={'business_slug': business.slug})
        booked = book(APIClient(), url, pedro, service, day)
    else:
        booked = book(owner, reverse('manual_appointment'), pedro, service, day)

    service.price = Decimal('40000')
    service.duration_minutes = 90
    service.save()
    booked.refresh_from_db()

    assert booked.price == Decimal('25000')
    assert booked.duration_minutes == 60
    assert booked.end_datetime - booked.start_datetime == dt.timedelta(minutes=60)


def test_report_does_not_change_when_the_price_goes_up(shop):
    business, service, pedro, day, owner = shop
    url = reverse('create_appointment', kwargs={'business_slug': business.slug})
    booked = book(APIClient(), url, pedro, service, day)
    owner.put(f'/api/appointments/panel/{booked.pk}/', {'status': 'completed'}, format='json')

    before = owner.get('/api/appointments/reports/').data['revenue']['total']
    service.price = Decimal('40000')
    service.save()
    after = owner.get('/api/appointments/reports/').data['revenue']['total']

    assert before == after == 25000.0


def test_panel_shows_the_booked_price_and_duration(shop):
    business, service, pedro, day, owner = shop
    booked = book(owner, reverse('manual_appointment'), pedro, service, day)
    service.duration_minutes = 90
    service.save()

    data = owner.get(f'/api/appointments/panel/{booked.pk}/').data
    assert data['duration_minutes'] == 60
    assert data['price'] == '25000.00'


def test_migration_fills_existing_appointments(shop):
    """Appointments made before the change take the price they have today and their real length."""
    business, service, pedro, day, _ = shop
    start = dt.datetime.combine(day, dt.time(10), tzinfo=BOGOTA)
    old = Appointment.objects.create(
        business=business,
        professional=pedro,
        service=service,
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(minutes=45),
        price=0,
        duration_minutes=0,
    )

    migration = importlib.import_module('appointments.migrations.0003_appointment_snapshots')
    migration.copy_from_service(apps, None)

    old.refresh_from_db()
    assert old.price == Decimal('25000')
    assert old.duration_minutes == 45


def test_appointment_created_elsewhere_still_keeps_the_price(shop):
    """The admin or a script creating an appointment directly must not leave it without a price."""
    business, service, pedro, day, _ = shop
    start = dt.datetime.combine(day, dt.time(10), tzinfo=BOGOTA)
    created = Appointment.objects.create(
        business=business,
        professional=pedro,
        service=service,
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(minutes=60),
    )
    assert created.price == Decimal('25000')
    assert created.duration_minutes == 60
