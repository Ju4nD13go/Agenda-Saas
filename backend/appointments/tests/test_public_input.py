"""Whatever a visitor sends to the public booking, the answer is a clear 400, never a 500
(issue #28). The panel's manual appointment checks its input the same way."""

import datetime as dt
import importlib
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps
from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment
from businesses.models import Service
from core.factories import (
    BusinessFactory,
    ProfessionalFactory,
    ScheduleFactory,
    ServiceFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db

BOGOTA = ZoneInfo('America/Bogota')
MISSING = object()
PHONE = 'Escribe un número de 10 dígitos, como 300 123 4567.'
NAME = 'Escribe tu nombre.'
WHO = 'Elige un profesional de la lista.'
WHAT = 'Elige un servicio de la lista.'
WHEN = 'Elige una hora de la lista.'


@pytest.fixture
def shop():
    """Pedro does 60-minute cuts next week, 9:00 a.m. to 6:00 p.m., on one day only."""
    business = BusinessFactory()
    service = ServiceFactory(business=business, name='Corte', duration_minutes=60)
    pedro = ProfessionalFactory(business=business, user=UserFactory(first_name='Pedro'))
    pedro.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=7)
    ScheduleFactory(
        professional=pedro, day_of_week=day.weekday(), start_time=dt.time(9), end_time=dt.time(18)
    )
    return business, service, pedro, day


def booking(shop, hour=10, **changes):
    _, service, pedro, day = shop
    data = {
        'professional_id': pedro.pk,
        'service_id': service.pk,
        'start_datetime': dt.datetime.combine(day, dt.time(hour), tzinfo=BOGOTA).isoformat(),
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
        **changes,
    }
    return {key: value for key, value in data.items() if value is not MISSING}


def send(flow, business, data):
    client = APIClient()
    if flow == 'public':
        url = reverse('create_appointment', kwargs={'business_slug': business.slug})
    else:
        client.force_authenticate(business.owner)
        url = reverse('manual_appointment')
    return client.post(url, data, format='json')


both_flows = pytest.mark.parametrize('flow', ['public', 'manual'])


@both_flows
@pytest.mark.parametrize(
    'field, value, message',
    [
        ('client_name', 'x' * 101, 'Escribe un nombre más corto (máximo 100 letras).'),
        ('client_name', '   ', NAME),
        ('client_name', MISSING, NAME),
        ('client_name', None, NAME),
        ('client_phone', '300 123 456', PHONE),
        ('client_phone', '30012345678', PHONE),
        ('client_phone', 'tres cero cero', PHONE),
        ('client_phone', '3' * 30, PHONE),
        ('client_phone', '2001234567', PHONE),
        ('client_phone', '3' + '٠' * 9, PHONE),  # Arabic-Indic digits would break wa.me
        ('client_phone', '3' + '０' * 9, PHONE),  # full-width digits
        ('client_phone', MISSING, 'Escribe tu número de celular.'),
        ('professional_id', 'abc', WHO),
        ('professional_id', -1, WHO),
        ('professional_id', MISSING, WHO),
        ('service_id', '1; drop table', WHAT),
        ('service_id', [1], WHAT),
        ('start_datetime', 'mañana', WHEN),
        ('start_datetime', 12345, WHEN),
        ('start_datetime', MISSING, WHEN),
    ],
)
def test_bad_input_gets_a_clear_answer(flow, shop, field, value, message):
    response = send(flow, shop[0], booking(shop, **{field: value}))

    assert response.status_code == 400
    assert response.data == {field: [message]}
    assert not Appointment.objects.exists()


@both_flows
@pytest.mark.parametrize('body', [['Carlos'], 'Carlos', 42])
def test_a_body_that_is_not_an_object(flow, shop, body):
    response = send(flow, shop[0], body)
    assert response.status_code == 400
    assert response.data == {'error': 'Revisa los datos de la reserva.'}


@both_flows
def test_a_body_nested_thousands_of_times_is_refused(flow, shop):
    """Python gives up reading it (RecursionError); that must be a 400, not a 500."""
    client = APIClient()
    if flow == 'public':
        url = reverse('create_appointment', kwargs={'business_slug': shop[0].slug})
    else:
        client.force_authenticate(shop[0].owner)
        url = reverse('manual_appointment')

    response = client.post(url, '[' * 100_000, content_type='application/json')

    assert response.status_code == 400


@both_flows
@pytest.mark.parametrize(
    'typed, saved',
    [
        ('+57 300-123 4567', '3001234567'),
        ('(300) 123.4567', '3001234567'),
        ('57 300 123 4567', '3001234567'),
        ('300 123 4567', '3001234567'),
        ('602 555 1234', '6025551234'),  # a landline in Cali
    ],
)
def test_phones_are_saved_with_their_ten_digits(flow, shop, typed, saved):
    response = send(flow, shop[0], booking(shop, client_phone=typed))
    assert response.status_code == 201, response.data
    assert Appointment.objects.get().client_phone == saved


@both_flows
def test_names_are_saved_without_extra_spaces(flow, shop):
    send(flow, shop[0], booking(shop, client_name='  Carlos   Ruiz '))
    assert Appointment.objects.get().client_name == 'Carlos   Ruiz'


@both_flows
def test_a_date_far_in_the_future_is_a_clear_answer(flow, shop):
    response = send(flow, shop[0], booking(shop, start_datetime='9999-12-31T10:00:00+05:00'))
    assert response.status_code == 400
    assert 'error' in response.data


def test_notes_in_the_panel_have_a_limit(shop):
    response = send('manual', shop[0], booking(shop, notes='n' * 501))
    assert response.status_code == 400
    assert response.data == {'notes': ['Escribe una nota más corta (máximo 500 letras).']}


def test_notes_in_the_panel_are_saved(shop):
    assert (
        send('manual', shop[0], booking(shop, notes='Trae su propia cuchilla')).status_code == 201
    )
    assert Appointment.objects.get().notes == 'Trae su propia cuchilla'


def test_a_visitor_cannot_leave_notes(shop):
    send('public', shop[0], booking(shop, notes='Escrito por un visitante'))
    assert Appointment.objects.get().notes == ''


# --- Free slots ----------------------------------------------------------------------------


def slots(shop, date):
    business, service, pedro, _ = shop
    url = reverse(
        'available_slots',
        kwargs={
            'business_slug': business.slug,
            'professional_id': pedro.pk,
            'service_id': service.pk,
        },
    )
    return APIClient().get(url, {'date': date})


@pytest.mark.parametrize('date', ['9999-12-31', 'a year and a day'])
def test_free_slots_only_go_a_year_ahead(shop, date):
    if date == 'a year and a day':
        date = (timezone.localdate() + dt.timedelta(days=366)).isoformat()
    response = slots(shop, date)
    assert response.status_code == 400
    assert response.data == {'error': 'Solo se puede reservar hasta un año adelante.'}


def test_free_slots_a_year_ahead_still_answer(shop):
    date = (timezone.localdate() + dt.timedelta(days=365)).isoformat()
    assert slots(shop, date).status_code == 200


# --- Limits per visitor --------------------------------------------------------------------


def test_the_public_limits():
    rates = settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']
    assert rates['booking'] == '10/hour'
    assert rates['public_view'] == '300/hour'


def test_one_visitor_cannot_book_without_end(shop, monkeypatch):
    from appointments.views import BookingThrottle

    monkeypatch.setattr(BookingThrottle, 'THROTTLE_RATES', {'booking': '2/hour'})
    codes = [send('public', shop[0], booking(shop, hour=hour)).status_code for hour in (10, 11, 12)]
    assert codes == [201, 201, 429]


def test_the_owner_booking_from_the_panel_has_no_visitor_limit(shop, monkeypatch):
    from appointments.views import BookingThrottle

    monkeypatch.setattr(BookingThrottle, 'THROTTLE_RATES', {'booking': '1/hour'})
    codes = [send('manual', shop[0], booking(shop, hour=hour)).status_code for hour in (10, 11)]
    assert codes == [201, 201]


def test_the_public_page_and_free_slots_share_a_limit(shop, monkeypatch):
    from appointments.views import PublicViewThrottle

    monkeypatch.setattr(PublicViewThrottle, 'THROTTLE_RATES', {'public_view': '2/hour'})
    page = reverse('public_business', kwargs={'business_slug': shop[0].slug})
    day = shop[3].isoformat()

    codes = [
        APIClient().get(page).status_code,
        slots(shop, day).status_code,
        APIClient().get(page).status_code,
    ]

    assert codes == [200, 200, 429]


# --- Durations -----------------------------------------------------------------------------


@pytest.mark.parametrize('minutes', [0, 4])
def test_a_service_lasts_at_least_five_minutes(minutes):
    business = BusinessFactory()
    client = APIClient()
    client.force_authenticate(business.owner)

    response = client.post(
        '/api/businesses/me/services/',
        {'name': 'Rápido', 'duration_minutes': minutes, 'price': '10000'},
        format='json',
    )

    assert response.status_code == 400
    assert response.data == {'duration_minutes': ['Un servicio dura al menos 5 minutos.']}


def test_a_five_minute_service_is_fine():
    business = BusinessFactory()
    client = APIClient()
    client.force_authenticate(business.owner)
    response = client.post(
        '/api/businesses/me/services/',
        {'name': 'Cejas', 'duration_minutes': 5, 'price': '8000'},
        format='json',
    )
    assert response.status_code == 201


def test_the_database_refuses_a_service_shorter_than_five_minutes():
    with pytest.raises(IntegrityError), transaction.atomic():
        ServiceFactory(duration_minutes=0)


def test_the_database_refuses_an_appointment_that_ends_when_it_starts(shop):
    """A zero-minute appointment would slip past the rule against overlapping ones."""
    business, service, pedro, day = shop
    start = dt.datetime.combine(day, dt.time(10), tzinfo=BOGOTA)
    with pytest.raises(IntegrityError), transaction.atomic():
        Appointment.objects.create(
            business=business,
            professional=pedro,
            service=service,
            client_name='Carlos',
            client_phone='3001234567',
            start_datetime=start,
            end_datetime=start,
        )


def without_the_rule(table, rule):
    """Old rows were saved before the rule existed. Dropping it here is undone when the test ends."""
    with connection.cursor() as cursor:
        # Run the checks the test's rows left pending, or PostgreSQL refuses to change the table
        cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
        cursor.execute(f'ALTER TABLE {table} DROP CONSTRAINT {rule}')


def test_migration_stops_and_names_the_services_that_are_too_short():
    """It never picks a duration for the owner: it says which services to fix."""
    ServiceFactory(duration_minutes=30)  # a fine one, left out of the list
    short = ServiceFactory(duration_minutes=30)
    without_the_rule('businesses_service', 'service_lasts_at_least_5_minutes')
    Service.objects.filter(pk=short.pk).update(duration_minutes=0)
    migration = importlib.import_module('businesses.migrations.0010_service_minimum_duration')

    with pytest.raises(RuntimeError, match=rf'\[{short.pk}\]'):
        migration.refuse_short_services(apps, None)

    short.refresh_from_db()
    assert short.duration_minutes == 0


def test_migration_goes_on_when_every_service_is_long_enough():
    ServiceFactory(duration_minutes=5)
    migration = importlib.import_module('businesses.migrations.0010_service_minimum_duration')
    migration.refuse_short_services(apps, None)


def test_migration_stops_and_names_the_appointments_that_end_when_they_start(shop):
    business, service, pedro, day = shop
    start = dt.datetime.combine(day, dt.time(10), tzinfo=BOGOTA)
    fine = Appointment.objects.create(
        business=business,
        professional=pedro,
        service=service,
        client_name='Carlos',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(minutes=60),
    )
    without_the_rule('appointments_appointment', 'appointment_ends_after_it_starts')
    empty = Appointment.objects.create(
        business=business,
        professional=pedro,
        service=service,
        client_name='Ana',
        client_phone='3001234568',
        start_datetime=start + dt.timedelta(hours=2),
        end_datetime=start + dt.timedelta(hours=2),
    )
    migration = importlib.import_module('appointments.migrations.0005_appointment_ends_after_start')

    with pytest.raises(RuntimeError, match=rf'\[{empty.pk}\]'):
        migration.refuse_empty_appointments(apps, None)

    Appointment.objects.filter(pk=empty.pk).delete()
    migration.refuse_empty_appointments(apps, None)
    assert Appointment.objects.filter(pk=fine.pk).exists()
