"""The owner of one business can never see or change another business's data (rule 1), and a
professional (staff) sees only their own agenda inside their business.

Every API endpoint must be listed in ISOLATION_CHECKED or NOT_TENANT_DATA below, so a new
endpoint without an isolation test makes this suite fail.
"""

import datetime as dt
import importlib
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment, Schedule, TimeBlock
from core.factories import (
    BusinessFactory,
    ProfessionalFactory,
    ScheduleFactory,
    ServiceFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db

BOGOTA = ZoneInfo('America/Bogota')

ISOLATION_CHECKED = {
    'my_business',
    'services',
    'service_detail',
    'professionals',
    'professional_detail',
    'schedules',
    'schedule_detail',
    'time_blocks',
    'appointment_list',
    'appointment_detail',
    'manual_appointment',
    'reports',
    'available_slots',
    'public_business',
    'create_appointment',
    'users_me',
    'invitations',  # businesses/tests/test_invitations.py
    'invitation_detail',
    'invitation_resend',
}
NOT_TENANT_DATA = {
    'create_business',  # creates the caller's own business
    'register',
    'token_obtain_pair',
    'token_refresh',
    'logout',
    'invitation_public',  # by secret token, no business from the client
    'invitation_accept',
    # Account links by secret token; they act only on the account the token belongs to
    'password_forgot',
    'password_reset',
    'confirm_email',
    'confirm_email_resend',  # only the caller's own account
    'change_email',  # only the caller's own account
}


def api_url_names(resolver=None, prefix=''):
    resolver = resolver or get_resolver()
    for entry in resolver.url_patterns:
        route = prefix + str(entry.pattern)
        if isinstance(entry, URLResolver):
            yield from api_url_names(entry, route)
        elif isinstance(entry, URLPattern) and route.startswith('api/'):
            yield entry.name


def test_every_api_endpoint_has_an_isolation_test():
    missing = set(api_url_names()) - ISOLATION_CHECKED - NOT_TENANT_DATA
    assert not missing, f'Add an isolation test for: {sorted(missing)}'


@pytest.fixture
def victim():
    """Another business with a bit of everything."""
    business = BusinessFactory(name='Barbería Ajena')
    service = ServiceFactory(business=business, name='Corte ajeno', price=30000)
    professional = ProfessionalFactory(
        business=business, user=UserFactory(first_name='Ajeno', email='ajeno@example.com')
    )
    professional.services.add(service)
    day = timezone.localdate() + dt.timedelta(days=7)
    schedule = ScheduleFactory(professional=professional, day_of_week=day.weekday())
    start = dt.datetime.combine(day, dt.time(9), tzinfo=BOGOTA)
    block = TimeBlock.objects.create(
        professional=professional,
        start_datetime=start + dt.timedelta(hours=1),
        end_datetime=start + dt.timedelta(hours=2),
    )
    appointment = Appointment.objects.create(
        business=business,
        professional=professional,
        service=service,
        client_name='Cliente Ajena',
        client_phone='3109999999',
        start_datetime=start,
        end_datetime=start + dt.timedelta(hours=1),
        status='completed',
    )
    return {
        'business': business,
        'service': service,
        'professional': professional,
        'schedule': schedule,
        'block': block,
        'appointment': appointment,
        'day': day,
    }


@pytest.fixture
def intruder():
    """The owner of a different business, logged in."""
    business = BusinessFactory(name='Mi Barbería')
    own_service = ServiceFactory(business=business)
    own_professional = ProfessionalFactory(business=business)
    own_professional.services.add(own_service)
    client = APIClient()
    client.force_authenticate(business.owner)
    client.business = business
    client.own_professional = own_professional
    return client


def assert_untouched(victim):
    for name in ('business', 'service', 'professional', 'schedule', 'block', 'appointment'):
        obj = victim[name]
        before = {f.attname: getattr(obj, f.attname) for f in obj._meta.concrete_fields}
        obj.refresh_from_db()
        after = {f.attname: getattr(obj, f.attname) for f in obj._meta.concrete_fields}
        assert before == after, f'{name} of the other business changed'
    assert list(victim['professional'].services.all()) == [victim['service']]


def no_trace(response, victim):
    text = response.content.decode()
    for secret in ('Barbería Ajena', 'Corte ajeno', 'Cliente Ajena', '3109999999', 'ajeno@'):
        assert secret not in text


# --- Reading -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    'url',
    [
        '/api/businesses/me/',
        '/api/businesses/me/services/',
        '/api/businesses/me/professionals/',
        '/api/appointments/panel/',
        '/api/appointments/reports/',
    ],
)
def test_own_lists_never_include_the_other_business(url, intruder, victim):
    response = intruder.get(url)
    assert response.status_code == 200
    no_trace(response, victim)


def test_appointment_list_filtered_by_the_other_business_day(intruder, victim):
    response = intruder.get('/api/appointments/panel/', {'date': victim['day'].isoformat()})
    assert response.status_code == 200
    assert response.data == []


def test_report_counts_only_own_appointments(intruder, victim):
    report = intruder.get('/api/appointments/reports/').data
    assert report['summary']['total'] == 0
    assert report['revenue']['total'] == 0


@pytest.mark.parametrize(
    'url',
    [
        '/api/appointments/panel/{appointment}/',
        '/api/appointments/professionals/{professional}/schedules/',
        '/api/appointments/professionals/{professional}/time-blocks/',
    ],
)
def test_reading_the_other_business_by_id(url, intruder, victim):
    response = intruder.get(url.format(**{k: getattr(v, 'pk', v) for k, v in victim.items()}))
    assert response.status_code == 404
    no_trace(response, victim)


# --- Changing ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('method', 'url', 'data'),
    [
        ('put', '/api/businesses/me/services/{service}/', {'price': '1.00'}),
        ('delete', '/api/businesses/me/services/{service}/', None),
        ('put', '/api/businesses/me/professionals/{professional}/', {'bio': 'hackeado'}),
        ('delete', '/api/businesses/me/professionals/{professional}/', None),
        ('put', '/api/appointments/panel/{appointment}/', {'status': 'cancelled'}),
        (
            'post',
            '/api/appointments/professionals/{professional}/schedules/',
            {'day_of_week': 6, 'start_time': '08:00', 'end_time': '09:00'},
        ),
        (
            'put',  # the whole week at once
            '/api/appointments/professionals/{professional}/schedules/',
            [{'day_of_week': 6, 'start_time': '08:00', 'end_time': '09:00'}],
        ),
        (
            'put',
            '/api/appointments/professionals/{professional}/schedules/{schedule}/',
            {'end_time': '23:00'},
        ),
        ('delete', '/api/appointments/professionals/{professional}/schedules/{schedule}/', None),
        (
            'put',
            '/api/appointments/professionals/{own_professional}/schedules/{schedule}/',
            {'end_time': '23:00'},
        ),
        (
            'post',
            '/api/appointments/professionals/{professional}/time-blocks/',
            {'start_datetime': '2030-01-01T10:00:00Z', 'end_datetime': '2030-01-01T11:00:00Z'},
        ),
    ],
)
def test_changing_the_other_business_by_id(method, url, data, intruder, victim):
    ids = {k: getattr(v, 'pk', v) for k, v in victim.items()}
    ids['own_professional'] = intruder.own_professional.pk
    schedules_before = Schedule.objects.count()
    blocks_before = TimeBlock.objects.count()

    response = getattr(intruder, method)(url.format(**ids), data, format='json')

    assert response.status_code == 404
    no_trace(response, victim)
    assert_untouched(victim)
    assert Schedule.objects.count() == schedules_before
    assert TimeBlock.objects.count() == blocks_before


def test_manual_booking_with_the_other_business_professional(intruder, victim):
    start = dt.datetime.combine(victim['day'], dt.time(10), tzinfo=BOGOTA)
    response = intruder.post(
        '/api/appointments/panel/manual/',
        {
            'professional_id': victim['professional'].pk,
            'service_id': victim['service'].pk,
            'start_datetime': start.isoformat(),
            'client_name': 'Carlos Ruiz',
            'client_phone': '3001234567',
        },
        format='json',
    )
    assert response.status_code == 404
    assert Appointment.objects.count() == 1


def test_adding_a_professional_cannot_take_the_other_business_services(intruder, victim):
    newcomer = UserFactory(email='nuevo@example.com')
    response = intruder.post(
        '/api/businesses/me/professionals/',
        {'email': newcomer.email, 'service_ids': [victim['service'].pk]},
        format='json',
    )
    assert response.status_code == 400
    assert not intruder.business.professionals.filter(user=newcomer).exists()


def test_editing_a_professional_cannot_take_the_other_business_services(intruder, victim):
    own = intruder.own_professional
    response = intruder.put(
        f'/api/businesses/me/professionals/{own.pk}/',
        {'service_ids': [victim['service'].pk]},
        format='json',
    )
    assert response.status_code == 400
    assert victim['service'] not in own.services.all()


def test_cannot_add_the_other_business_professional_to_own_team(intruder, victim):
    response = intruder.post(
        '/api/businesses/me/professionals/',
        {'email': victim['professional'].user.email},
        format='json',
    )
    unknown = intruder.post(
        '/api/businesses/me/professionals/', {'email': 'nadie@example.com'}, format='json'
    )
    # Same answer as an email without an account: nothing is learned about the other team
    assert response.status_code == unknown.status_code == 400
    assert response.data == unknown.data
    no_trace(response, victim)
    assert_untouched(victim)


def test_mixing_own_and_other_services_assigns_nothing(intruder, victim):
    own = intruder.own_professional
    before = list(own.services.all())
    response = intruder.put(
        f'/api/businesses/me/professionals/{own.pk}/',
        {'service_ids': [before[0].pk, victim['service'].pk]},
        format='json',
    )
    assert response.status_code == 400
    assert list(own.services.all()) == before


def test_updating_own_business_changes_only_own(intruder, victim):
    response = intruder.put(
        '/api/businesses/me/',
        {'name': 'Nuevo nombre', 'owner': victim['business'].owner.pk, 'id': victim['business'].pk},
        format='json',
    )
    assert response.status_code == 200
    intruder.business.refresh_from_db()
    assert intruder.business.name == 'Nuevo nombre'
    assert intruder.business.owner != victim['business'].owner
    assert_untouched(victim)


def test_new_service_always_belongs_to_own_business(intruder, victim):
    response = intruder.post(
        '/api/businesses/me/services/',
        {
            'name': 'Barba',
            'duration_minutes': 30,
            'price': '15000',
            'business': victim['business'].pk,
        },
        format='json',
    )
    assert response.status_code == 201
    assert not victim['business'].services.filter(name='Barba').exists()


@pytest.mark.parametrize('flow', ['manual', 'public'])
def test_own_professional_with_the_other_business_service(flow, intruder, victim):
    start = dt.datetime.combine(victim['day'], dt.time(10), tzinfo=BOGOTA)
    payload = {
        'professional_id': intruder.own_professional.pk,
        'service_id': victim['service'].pk,
        'start_datetime': start.isoformat(),
        'client_name': 'Carlos Ruiz',
        'client_phone': '3001234567',
    }
    if flow == 'manual':
        response = intruder.post('/api/appointments/panel/manual/', payload, format='json')
    else:
        url = f'/api/appointments/public/{intruder.business.slug}/book/'
        response = APIClient().post(url, payload, format='json')
    assert response.status_code == 404
    assert Appointment.objects.count() == 1


@pytest.mark.parametrize(
    'url',
    [
        '/api/businesses/me/',
        '/api/businesses/me/services/',
        '/api/businesses/me/professionals/',
        '/api/appointments/panel/',
        '/api/appointments/panel/{appointment}/',
        '/api/appointments/reports/',
        '/api/appointments/professionals/{professional}/schedules/',
    ],
)
def test_user_without_a_business_sees_nothing(url, victim):
    """Someone with an account who belongs to no business."""
    stranger = APIClient()
    stranger.force_authenticate(UserFactory())
    response = stranger.get(url.format(**{k: getattr(v, 'pk', v) for k, v in victim.items()}))
    assert response.status_code == 404
    no_trace(response, victim)


def test_migration_removes_services_assigned_across_businesses(intruder, victim):
    own = intruder.own_professional
    own.services.add(victim['service'])

    migration = importlib.import_module('businesses.migrations.0005_remove_cross_business_services')
    migration.remove_cross_business_links(apps, None)

    assert victim['service'] not in own.services.all()
    assert own.services.count() == 1
    assert list(victim['professional'].services.all()) == [victim['service']]


# --- Public pages: only active, public data of the business in the address ----------------


@pytest.mark.parametrize('mix', ['other_professional', 'other_service'])
def test_public_slots_never_mix_businesses(mix, intruder, victim):
    own = intruder.business
    professional = (
        victim['professional'] if mix == 'other_professional' else intruder.own_professional
    )
    service = own.services.first() if mix == 'other_professional' else victim['service']
    url = (
        f'/api/appointments/public/{own.slug}/professionals/{professional.pk}'
        f'/services/{service.pk}/slots/'
    )
    assert APIClient().get(url, {'date': victim['day'].isoformat()}).status_code == 404


def test_public_booking_never_mixes_businesses(intruder, victim):
    start = dt.datetime.combine(victim['day'], dt.time(10), tzinfo=BOGOTA)
    response = APIClient().post(
        f'/api/appointments/public/{intruder.business.slug}/book/',
        {
            'professional_id': victim['professional'].pk,
            'service_id': victim['service'].pk,
            'start_datetime': start.isoformat(),
            'client_name': 'Carlos Ruiz',
            'client_phone': '3001234567',
        },
        format='json',
    )
    assert response.status_code == 404
    assert Appointment.objects.count() == 1


def test_public_page_shows_only_its_own_business(intruder, victim):
    response = APIClient().get(f'/api/appointments/public/{intruder.business.slug}/')
    assert response.status_code == 200
    no_trace(response, victim)


# --- Professionals (staff): only their own agenda ------------------------------------------


@pytest.fixture
def team():
    """A business where Pedro (staff, logged in) and Laura each have an appointment."""
    business = BusinessFactory(name='Barbería Equipo')
    service = ServiceFactory(business=business)
    day = timezone.localdate() + dt.timedelta(days=7)
    people = {}
    for hour, name in ((9, 'Pedro'), (10, 'Laura')):
        professional = ProfessionalFactory(
            business=business,
            user=UserFactory(first_name=name, email=f'{name.lower()}@example.com'),
        )
        professional.services.add(service)
        schedule = ScheduleFactory(
            professional=professional,
            day_of_week=day.weekday(),
            start_time=dt.time(8),
            end_time=dt.time(18),
        )
        start = dt.datetime.combine(day, dt.time(hour), tzinfo=BOGOTA)
        appointment = Appointment.objects.create(
            business=business,
            professional=professional,
            service=service,
            client_name=f'Cliente de {name}',
            client_phone=f'300000000{hour % 10}',
            start_datetime=start,
            end_datetime=start + dt.timedelta(hours=1),
            status='confirmed',
        )
        people[name] = {
            'professional': professional,
            'schedule': schedule,
            'appointment': appointment,
        }
    client = APIClient()
    client.force_authenticate(people['Pedro']['professional'].user)
    return {'client': client, 'business': business, 'service': service, 'day': day, **people}


def test_staff_agenda_lists_only_their_appointments(team):
    response = team['client'].get('/api/appointments/panel/')
    assert response.status_code == 200
    assert [a['id'] for a in response.data] == [team['Pedro']['appointment'].pk]
    assert 'Cliente de Laura' not in response.content.decode()


@pytest.mark.parametrize(
    ('method', 'data'), [('get', None), ('put', {'status': 'cancelled', 'notes': 'x'})]
)
def test_staff_cannot_see_or_change_a_colleague_appointment(method, data, team):
    laura = team['Laura']['appointment']
    response = getattr(team['client'], method)(
        f'/api/appointments/panel/{laura.pk}/', data, format='json'
    )
    assert response.status_code == 404
    laura.refresh_from_db()
    assert laura.status == 'confirmed'


def test_staff_can_add_notes_to_their_own_appointment(team):
    own = team['Pedro']['appointment']
    response = team['client'].put(
        f'/api/appointments/panel/{own.pk}/', {'notes': 'Prefiere tijera'}, format='json'
    )
    assert response.status_code == 200
    own.refresh_from_db()
    assert (own.notes, own.status) == ('Prefiere tijera', 'confirmed')


def test_staff_can_update_their_own_appointment(team):
    own = team['Pedro']['appointment']
    response = team['client'].put(
        f'/api/appointments/panel/{own.pk}/', {'status': 'completed'}, format='json'
    )
    assert response.status_code == 200
    own.refresh_from_db()
    assert own.status == 'completed'


@pytest.mark.parametrize(
    ('method', 'url', 'data'),
    [
        ('get', '/api/appointments/reports/', None),
        ('get', '/api/businesses/me/professionals/', None),
        ('post', '/api/businesses/me/professionals/', {'email': 'nuevo@example.com'}),
        ('put', '/api/businesses/me/professionals/{Pedro}/', {'bio': 'x'}),
        ('put', '/api/businesses/me/', {'name': 'Otro nombre'}),
        ('post', '/api/businesses/me/services/', {'name': 'X', 'duration_minutes': 30, 'price': 1}),
        ('put', '/api/businesses/me/services/{service}/', {'price': '1.00'}),
        ('delete', '/api/businesses/me/services/{service}/', None),
        (
            'post',
            '/api/appointments/professionals/{Pedro}/schedules/',
            {'day_of_week': 6, 'start_time': '08:00', 'end_time': '09:00'},
        ),
        (
            'put',  # the whole week at once: their schedule is the owner's to set
            '/api/appointments/professionals/{Pedro}/schedules/',
            [{'day_of_week': 6, 'start_time': '08:00', 'end_time': '09:00'}],
        ),
        (
            'put',
            '/api/appointments/professionals/{Pedro}/schedules/{schedule}/',
            {'end_time': '23:00'},
        ),
        ('delete', '/api/appointments/professionals/{Pedro}/schedules/{schedule}/', None),
    ],
)
def test_staff_cannot_do_owner_tasks(method, url, data, team):
    ids = {
        'Pedro': team['Pedro']['professional'].pk,
        'schedule': team['Pedro']['schedule'].pk,
        'service': team['service'].pk,
    }
    response = getattr(team['client'], method)(url.format(**ids), data, format='json')
    assert response.status_code == 403
    assert response.data == {'error': 'Solo el dueño del negocio puede hacer esto.'}
    team['business'].refresh_from_db()
    assert team['business'].name == 'Barbería Equipo'
    assert Schedule.objects.count() == 2


@pytest.mark.parametrize(
    'url',
    [
        '/api/businesses/me/',
        '/api/businesses/me/services/',
        '/api/appointments/professionals/{Pedro}/schedules/',
        '/api/appointments/professionals/{Pedro}/time-blocks/',
    ],
)
def test_staff_can_read_what_their_agenda_needs(url, team):
    response = team['client'].get(url.format(Pedro=team['Pedro']['professional'].pk))
    assert response.status_code == 200


@pytest.mark.parametrize('kind', ['schedules', 'time-blocks'])
def test_staff_cannot_read_a_colleague_schedule(kind, team):
    laura = team['Laura']['professional'].pk
    response = team['client'].get(f'/api/appointments/professionals/{laura}/{kind}/')
    assert response.status_code == 404


def test_staff_blocks_time_only_in_their_own_agenda(team):
    block = {'start_datetime': '2030-01-01T10:00:00Z', 'end_datetime': '2030-01-01T11:00:00Z'}
    own = team['Pedro']['professional'].pk
    laura = team['Laura']['professional'].pk
    url = '/api/appointments/professionals/{}/time-blocks/'

    assert team['client'].post(url.format(laura), block, format='json').status_code == 404
    assert team['client'].post(url.format(own), block, format='json').status_code == 201
    assert TimeBlock.objects.get().professional_id == own


@pytest.mark.parametrize(('who', 'expected'), [('Pedro', 201), ('Laura', 404)])
def test_staff_adds_appointments_only_for_themselves(who, expected, team):
    start = dt.datetime.combine(team['day'], dt.time(14), tzinfo=BOGOTA)
    response = team['client'].post(
        '/api/appointments/panel/manual/',
        {
            'professional_id': team[who]['professional'].pk,
            'service_id': team['service'].pk,
            'start_datetime': start.isoformat(),
            'client_name': 'Carlos Ruiz',
            'client_phone': '3001234567',
        },
        format='json',
    )
    assert response.status_code == expected
    assert Appointment.objects.count() == (3 if expected == 201 else 2)


def test_deactivated_staff_loses_access(team):
    pedro = team['Pedro']['professional']
    pedro.is_active = False
    pedro.save()
    assert team['client'].get('/api/appointments/panel/').status_code == 404


def test_staff_never_sees_another_business(team, victim):
    for url in ('/api/businesses/me/', '/api/businesses/me/services/', '/api/appointments/panel/'):
        response = team['client'].get(url)
        assert response.status_code == 200
        no_trace(response, victim)
    other = victim['appointment'].pk
    assert team['client'].get(f'/api/appointments/panel/{other}/').status_code == 404


# --- Who am I -------------------------------------------------------------------------------


def test_me_tells_the_owner_role(intruder, victim):
    response = intruder.get('/api/users/me/')
    assert response.status_code == 200
    assert response.data['role'] == 'owner'
    assert response.data['business_name'] == 'Mi Barbería'
    no_trace(response, victim)


def test_me_tells_staff_their_professional(team):
    response = team['client'].get('/api/users/me/')
    assert response.data['role'] == 'staff'
    assert response.data['professional_id'] == team['Pedro']['professional'].pk
    assert 'laura' not in response.content.decode().lower()


def test_me_without_a_business():
    client = APIClient()
    client.force_authenticate(UserFactory())
    response = client.get('/api/users/me/')
    assert response.status_code == 200
    assert response.data['role'] is None
    assert response.data['business_name'] is None


def test_me_requires_a_session():
    assert APIClient().get('/api/users/me/').status_code == 401
