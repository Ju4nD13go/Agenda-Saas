"""Regression tests: slots and bookings must use zoneinfo and the business's own time zone.

Before this fix the views imported pytz, which is not a declared dependency, so slots and
bookings crashed on a clean install, and naive datetimes were always read as Bogotá time.
"""

import datetime as dt
import sys
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone

from appointments.models import Appointment, TimeBlock
from core.factories import BusinessFactory, ProfessionalFactory, ScheduleFactory, ServiceFactory

pytestmark = pytest.mark.django_db

UTC = dt.UTC


@pytest.fixture(autouse=True)
def without_pytz(monkeypatch):
    """Simulate a clean install: `import pytz` raises ImportError."""
    monkeypatch.setitem(sys.modules, 'pytz', None)


def make_business(tz_name='America/Bogota'):
    """A business with one 60-minute service and a professional working 09:00-11:00 next week."""
    business = BusinessFactory(timezone=tz_name)
    service = ServiceFactory(business=business, duration_minutes=60)
    professional = ProfessionalFactory(business=business)
    professional.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=7)
    ScheduleFactory(professional=professional, day_of_week=day.weekday())
    return business, service, professional, day


def local(day, hour, tz_name):
    return dt.datetime.combine(day, dt.time(hour, 0), tzinfo=ZoneInfo(tz_name))


def slots_url(business, professional, service):
    return reverse(
        'available_slots',
        kwargs={
            'business_slug': business.slug,
            'professional_id': professional.pk,
            'service_id': service.pk,
        },
    )


def booking_payload(professional, service, start):
    return {
        'professional_id': professional.pk,
        'service_id': service.pk,
        'start_datetime': start,
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
    }


class TestAvailableSlots:
    def test_returns_slots_without_pytz(self, api_client):
        business, service, professional, day = make_business()

        response = api_client.get(
            slots_url(business, professional, service), {'date': day.isoformat()}
        )

        assert response.status_code == 200
        assert response.data['slots'] == ['09:00', '09:30', '10:00']

    def test_existing_appointment_blocks_slot_in_business_timezone(self, api_client):
        tz_name = 'America/Mexico_City'  # UTC-6, one hour behind Bogotá
        business, service, professional, day = make_business(tz_name)
        Appointment.objects.create(
            business=business,
            professional=professional,
            service=service,
            client_name='Otra clienta',
            client_phone='3000000000',
            start_datetime=local(day, 9, tz_name),
            end_datetime=local(day, 10, tz_name),
        )

        response = api_client.get(
            slots_url(business, professional, service), {'date': day.isoformat()}
        )

        assert response.status_code == 200
        assert response.data['slots'] == ['10:00']

    def test_time_block_that_started_the_day_before_blocks_slots(self, api_client):
        business, service, professional, day = make_business()
        TimeBlock.objects.create(
            professional=professional,
            start_datetime=local(day - dt.timedelta(days=1), 20, 'America/Bogota'),
            end_datetime=local(day, 10, 'America/Bogota'),
            reason='Incapacidad',
        )

        response = api_client.get(
            slots_url(business, professional, service), {'date': day.isoformat()}
        )

        assert response.status_code == 200
        assert response.data['slots'] == ['10:00']


class TestPublicBooking:
    def url(self, business):
        return reverse('create_appointment', kwargs={'business_slug': business.slug})

    def test_naive_datetime_is_read_in_business_timezone(self, api_client):
        tz_name = 'America/Mexico_City'
        business, service, professional, day = make_business(tz_name)

        response = api_client.post(
            self.url(business),
            booking_payload(professional, service, f'{day.isoformat()}T10:00:00'),
            format='json',
        )

        assert response.status_code == 201
        appointment = Appointment.objects.get()
        assert appointment.start_datetime == local(day, 10, tz_name)
        assert appointment.start_datetime.astimezone(UTC).hour == 16
        assert appointment.end_datetime == local(day, 11, tz_name)

    def test_overlap_is_detected_in_business_timezone(self, api_client):
        tz_name = 'America/Mexico_City'
        business, service, professional, day = make_business(tz_name)
        Appointment.objects.create(
            business=business,
            professional=professional,
            service=service,
            client_name='Otra clienta',
            client_phone='3000000000',
            start_datetime=local(day, 10, tz_name),
            end_datetime=local(day, 11, tz_name),
        )

        response = api_client.post(
            self.url(business),
            booking_payload(professional, service, f'{day.isoformat()}T10:00:00'),
            format='json',
        )

        assert response.status_code == 400
        assert Appointment.objects.count() == 1

    def test_past_datetime_is_rejected(self, api_client):
        business, service, professional, _ = make_business()
        yesterday = timezone.localdate() - dt.timedelta(days=1)

        response = api_client.post(
            self.url(business),
            booking_payload(professional, service, f'{yesterday.isoformat()}T10:00:00'),
            format='json',
        )

        assert response.status_code == 400
        assert not Appointment.objects.exists()


class TestManualBooking:
    def test_naive_datetime_is_read_in_business_timezone(self, api_client):
        tz_name = 'America/Mexico_City'
        business, service, professional, day = make_business(tz_name)
        api_client.force_authenticate(user=business.owner)

        response = api_client.post(
            reverse('manual_appointment'),
            booking_payload(professional, service, f'{day.isoformat()}T09:00:00'),
            format='json',
        )

        assert response.status_code == 201
        appointment = Appointment.objects.get()
        assert appointment.start_datetime == local(day, 9, tz_name)
        assert appointment.end_datetime == local(day, 10, tz_name)
