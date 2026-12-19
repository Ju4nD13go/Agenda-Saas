"""Public booking, manual booking and free slots must follow the same rules (issue #5)."""

import datetime as dt
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment, TimeBlock
from appointments.services.availability import BookingError, free_slots, validate_booking
from core.factories import (
    BusinessFactory,
    ProfessionalFactory,
    ScheduleFactory,
    ServiceFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db

BOGOTA = ZoneInfo('America/Bogota')


@pytest.fixture
def shop():
    """Pedro does 60-minute cuts next week, 9:00 a.m. to 6:00 p.m., on one day only."""
    business = BusinessFactory()
    service = ServiceFactory(business=business, name='Corte', duration_minutes=60)
    pedro = ProfessionalFactory(business=business, user=UserFactory(first_name='Pedro'))
    pedro.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=7)
    ScheduleFactory(
        professional=pedro,
        day_of_week=day.weekday(),
        start_time=dt.time(9),
        end_time=dt.time(18),
    )
    return business, service, pedro, day


def at(day, hour, minute=0):
    return dt.datetime.combine(day, dt.time(hour, minute), tzinfo=BOGOTA)


def book(flow, business, professional, service, start):
    payload = {
        'professional_id': professional.pk,
        'service_id': service.pk,
        'start_datetime': start.isoformat(),
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
    }
    client = APIClient()
    if flow == 'public':
        url = reverse('create_appointment', kwargs={'business_slug': business.slug})
    else:
        client.force_authenticate(business.owner)
        url = reverse('manual_appointment')
    return client.post(url, payload, format='json')


def slots(business, professional, service, day):
    url = reverse(
        'available_slots',
        kwargs={
            'business_slug': business.slug,
            'professional_id': professional.pk,
            'service_id': service.pk,
        },
    )
    return APIClient().get(url, {'date': day.isoformat()})


both_flows = pytest.mark.parametrize('flow', ['public', 'manual'])


@both_flows
def test_booking_inside_the_schedule_works(flow, shop):
    business, service, pedro, day = shop
    response = book(flow, business, pedro, service, at(day, 17))
    assert response.status_code == 201


@both_flows
def test_before_opening_explains_the_working_hours(flow, shop):
    business, service, pedro, day = shop
    response = book(flow, business, pedro, service, at(day, 8))
    assert response.status_code == 400
    assert 'Pedro atiende ese día de 9:00 a. m. a 6:00 p. m.' in response.data['error']


@both_flows
def test_service_cannot_end_after_closing(flow, shop):
    business, service, pedro, day = shop
    response = book(flow, business, pedro, service, at(day, 17, 30))
    assert response.status_code == 400
    assert '6:00 p. m.' in response.data['error']


@both_flows
def test_day_off(flow, shop):
    business, service, pedro, day = shop
    response = book(flow, business, pedro, service, at(day + dt.timedelta(days=1), 10))
    assert response.status_code == 400
    assert 'Pedro no atiende ese día' in response.data['error']


@both_flows
def test_day_marked_as_not_working(flow, shop):
    business, service, pedro, day = shop
    pedro.schedules.update(is_working=False)
    response = book(flow, business, pedro, service, at(day, 10))
    assert response.status_code == 400
    assert 'Pedro no atiende ese día' in response.data['error']


@both_flows
def test_blocked_time(flow, shop):
    business, service, pedro, day = shop
    TimeBlock.objects.create(
        professional=pedro, start_datetime=at(day, 12), end_datetime=at(day, 14), reason='Almuerzo'
    )
    response = book(flow, business, pedro, service, at(day, 13, 30))
    assert response.status_code == 400
    assert response.data['error'] == 'Esa hora ya no está disponible. Elige otra hora.'


@both_flows
def test_past_time(flow, shop):
    business, service, pedro, _ = shop
    response = book(flow, business, pedro, service, timezone.now() - dt.timedelta(hours=1))
    assert response.status_code == 400
    assert 'ya pasó' in response.data['error']


@both_flows
def test_service_the_professional_does_not_offer(flow, shop):
    business, service, pedro, day = shop
    dye = ServiceFactory(business=business, name='Tinte')
    response = book(flow, business, pedro, dye, at(day, 10))
    assert response.status_code == 400
    assert 'Pedro no hace Tinte' in response.data['error']


@both_flows
def test_taken_time(flow, shop):
    business, service, pedro, day = shop
    assert book(flow, business, pedro, service, at(day, 10)).status_code == 201
    response = book(flow, business, pedro, service, at(day, 10, 30))
    assert response.status_code == 400
    assert response.data['error'] == 'Esa hora ya no está disponible. Elige otra hora.'


@both_flows
def test_cancelled_appointment_frees_the_time(flow, shop):
    business, service, pedro, day = shop
    assert book(flow, business, pedro, service, at(day, 10)).status_code == 201
    Appointment.objects.update(status='cancelled')
    assert book(flow, business, pedro, service, at(day, 10)).status_code == 201


@both_flows
def test_service_of_another_business(flow, shop):
    business, _, pedro, day = shop
    other = ServiceFactory()
    pedro.services.add(other)
    assert book(flow, business, pedro, other, at(day, 10)).status_code == 404


def test_slots_follow_the_same_rules(shop):
    business, service, pedro, day = shop
    TimeBlock.objects.create(
        professional=pedro, start_datetime=at(day, 12), end_datetime=at(day, 14)
    )
    assert book('public', business, pedro, service, at(day, 15)).status_code == 201

    response = slots(business, pedro, service, day)
    assert response.status_code == 200
    assert response.data['slots'] == [
        '09:00', '09:30', '10:00', '10:30', '11:00', '14:00', '16:00', '16:30', '17:00'
    ]  # fmt: skip


def test_no_slots_on_a_day_off(shop):
    business, service, pedro, day = shop
    assert slots(business, pedro, service, day + dt.timedelta(days=1)).data['slots'] == []


def test_no_slots_for_a_service_the_professional_does_not_offer(shop):
    business, _, pedro, day = shop
    dye = ServiceFactory(business=business, name='Tinte')
    assert slots(business, pedro, dye, day).data['slots'] == []


def test_every_free_slot_passes_the_booking_rules(shop):
    business, service, pedro, day = shop
    TimeBlock.objects.create(
        professional=pedro, start_datetime=at(day, 12), end_datetime=at(day, 14)
    )
    free = free_slots(pedro, service, day)
    assert len(free) == 12
    for start in free:
        validate_booking(pedro, service, start)


@both_flows
def test_starting_at_closing_time(flow, shop):
    business, service, pedro, day = shop
    assert book(flow, business, pedro, service, at(day, 18)).status_code == 400


@both_flows
def test_back_to_back_appointments(flow, shop):
    business, service, pedro, day = shop
    assert book(flow, business, pedro, service, at(day, 10)).status_code == 201
    assert book(flow, business, pedro, service, at(day, 11)).status_code == 201
    assert book(flow, business, pedro, service, at(day, 9)).status_code == 201


@both_flows
def test_times_off_the_half_hour_grid(flow, shop):
    """A 9:07 booking would leave gaps nobody can use."""
    business, service, pedro, day = shop
    response = book(flow, business, pedro, service, at(day, 9, 7))
    assert response.status_code == 400
    assert 'cada 30 minutos desde las 9:00 a. m.' in response.data['error']


@both_flows
def test_time_sent_in_utc_is_read_correctly(flow, shop):
    business, service, pedro, day = shop
    nine_in_bogota = dt.datetime.combine(day, dt.time(14), tzinfo=dt.UTC)
    response = book(flow, business, pedro, service, nine_in_bogota)
    assert response.status_code == 201
    assert book(flow, business, pedro, service, at(day, 9)).status_code == 400


@both_flows
@pytest.mark.parametrize('start', ['0001-01-01T00:00:00+05:00', '9999-12-31T23:30:00'])
def test_absurd_dates_get_a_clear_answer(flow, start, shop):
    business, service, pedro, _ = shop
    payload = {
        'professional_id': pedro.pk,
        'service_id': service.pk,
        'start_datetime': start,
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
    }
    client = APIClient()
    if flow == 'public':
        url = reverse('create_appointment', kwargs={'business_slug': business.slug})
    else:
        client.force_authenticate(business.owner)
        url = reverse('manual_appointment')
    assert client.post(url, payload, format='json').status_code == 400


@both_flows
def test_more_than_a_year_ahead(flow, shop):
    business, service, pedro, day = shop
    response = book(flow, business, pedro, service, at(day + dt.timedelta(weeks=53), 10))
    assert response.status_code == 400
    assert 'hasta un año' in response.data['error']


@both_flows
def test_professional_of_another_business(flow, shop):
    business, service, _, day = shop
    stranger = ProfessionalFactory()
    stranger.services.add(service)
    ScheduleFactory(professional=stranger, day_of_week=day.weekday())
    assert book(flow, business, stranger, service, at(day, 10)).status_code == 404


def test_slots_of_a_professional_of_another_business(shop):
    business, service, _, day = shop
    stranger = ProfessionalFactory()
    assert slots(business, stranger, service, day).status_code == 404


def test_slots_of_an_inactive_business(shop):
    business, service, pedro, day = shop
    business.is_active = False
    business.save()
    assert slots(business, pedro, service, day).status_code == 404


def test_slots_in_the_past(shop):
    business, service, pedro, _ = shop
    yesterday = timezone.localdate() - dt.timedelta(days=1)
    assert slots(business, pedro, service, yesterday).status_code == 400


def test_inactive_service_cannot_be_booked(shop):
    business, service, pedro, day = shop
    service.is_active = False
    service.save()
    with pytest.raises(BookingError):
        validate_booking(pedro, service, at(day, 10))
