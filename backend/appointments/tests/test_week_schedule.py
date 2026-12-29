"""Saving a professional's whole week at once (the onboarding's «Tu horario» and, later, the
team page). It replaces the week in one go, so trying again never duplicates a day."""

import datetime as dt

import pytest
from rest_framework.test import APIClient

from appointments.models import Schedule
from core.factories import BusinessFactory, ProfessionalFactory, ScheduleFactory

pytestmark = pytest.mark.django_db

MON_TO_SAT = [
    {'day_of_week': day, 'start_time': '09:00', 'end_time': '19:00', 'is_working': True}
    for day in range(6)
]


@pytest.fixture
def owner_and_professional():
    business = BusinessFactory()
    professional = ProfessionalFactory(business=business, user=business.owner)
    client = APIClient()
    client.force_authenticate(business.owner)
    return client, professional


def put_week(client, professional, week):
    return client.put(
        f'/api/appointments/professionals/{professional.pk}/schedules/', week, format='json'
    )


def week_of(professional):
    return [
        (s.day_of_week, s.start_time, s.end_time, s.is_working)
        for s in professional.schedules.order_by('day_of_week')
    ]


def test_saves_the_whole_week(owner_and_professional):
    client, professional = owner_and_professional

    response = put_week(client, professional, MON_TO_SAT)

    assert response.status_code == 200
    assert [day['day_of_week'] for day in response.data] == [0, 1, 2, 3, 4, 5]
    assert week_of(professional) == [(d, dt.time(9), dt.time(19), True) for d in range(6)]


def test_saving_again_replaces_it_and_never_duplicates(owner_and_professional):
    client, professional = owner_and_professional
    put_week(client, professional, MON_TO_SAT)

    shorter = [{'day_of_week': 0, 'start_time': '10:00', 'end_time': '14:00'}]
    response = put_week(client, professional, shorter)

    assert response.status_code == 200
    # Days left out are closed: the week is exactly what was sent
    assert week_of(professional) == [(0, dt.time(10), dt.time(14), True)]


def test_the_same_week_twice_is_harmless(owner_and_professional):
    """A phone that lost the answer and sends it again."""
    client, professional = owner_and_professional
    put_week(client, professional, MON_TO_SAT)
    response = put_week(client, professional, MON_TO_SAT)

    assert response.status_code == 200
    assert Schedule.objects.filter(professional=professional).count() == 6


def test_closing_before_opening_is_explained_and_changes_nothing(owner_and_professional):
    client, professional = owner_and_professional
    ScheduleFactory(professional=professional, day_of_week=2)
    before = week_of(professional)
    week = [*MON_TO_SAT[:5], {'day_of_week': 5, 'start_time': '19:00', 'end_time': '09:00'}]

    response = put_week(client, professional, week)

    assert response.status_code == 400
    assert response.data[5]['end_time'] == ['La hora de cierre debe ser después de la de apertura.']
    assert week_of(professional) == before


def test_a_day_twice_is_refused(owner_and_professional):
    client, professional = owner_and_professional
    week = [MON_TO_SAT[0], {**MON_TO_SAT[0], 'start_time': '14:00'}]

    response = put_week(client, professional, week)

    assert response.status_code == 400
    assert response.data == {'error': 'Cada día puede aparecer una sola vez.'}
    assert not Schedule.objects.exists()


def test_a_closed_day_does_not_need_sensible_hours(owner_and_professional):
    client, professional = owner_and_professional
    week = [{'day_of_week': 6, 'start_time': '00:00', 'end_time': '00:00', 'is_working': False}]

    response = put_week(client, professional, week)

    assert response.status_code == 200


def test_more_than_seven_days_is_refused(owner_and_professional):
    client, professional = owner_and_professional

    response = put_week(client, professional, MON_TO_SAT * 2)

    assert response.status_code == 400
    assert not Schedule.objects.exists()


def test_one_day_still_checks_its_hours(owner_and_professional):
    """The rule also holds when one day is added or changed on its own."""
    client, professional = owner_and_professional
    url = f'/api/appointments/professionals/{professional.pk}/schedules/'

    response = client.post(
        url, {'day_of_week': 0, 'start_time': '18:00', 'end_time': '08:00'}, format='json'
    )

    assert response.status_code == 400
    schedule = ScheduleFactory(professional=professional, day_of_week=1)
    response = client.put(f'{url}{schedule.pk}/', {'end_time': '08:00'}, format='json')
    assert response.status_code == 400
    assert response.data['end_time'] == ['La hora de cierre debe ser después de la de apertura.']


def test_an_empty_week_closes_every_day(owner_and_professional):
    """On purpose: the week is exactly what was sent (a vacation, a closed shop)."""
    client, professional = owner_and_professional
    put_week(client, professional, MON_TO_SAT)

    response = put_week(client, professional, [])

    assert response.status_code == 200
    assert not professional.schedules.exists()


def test_only_json_can_replace_the_week(owner_and_professional):
    """An empty form would read as an empty week and close every day by mistake."""
    client, professional = owner_and_professional
    put_week(client, professional, MON_TO_SAT)

    response = client.put(f'/api/appointments/professionals/{professional.pk}/schedules/', {})

    assert response.status_code == 415
    assert professional.schedules.count() == 6


DAY_TAKEN = 'Ese día ya tiene horario. Cámbialo en vez de agregar otro.'


def test_adding_a_day_that_already_has_hours_is_explained(owner_and_professional):
    """It used to be a 500 (the database refused the second row)."""
    client, professional = owner_and_professional
    ScheduleFactory(professional=professional, day_of_week=0)

    response = client.post(
        f'/api/appointments/professionals/{professional.pk}/schedules/',
        {'day_of_week': 0, 'start_time': '14:00', 'end_time': '18:00'},
        format='json',
    )

    assert response.status_code == 400
    assert response.data['day_of_week'] == [DAY_TAKEN]
    assert professional.schedules.count() == 1


def test_moving_a_day_onto_another_is_explained(owner_and_professional):
    client, professional = owner_and_professional
    ScheduleFactory(professional=professional, day_of_week=0)
    tuesday = ScheduleFactory(professional=professional, day_of_week=1)
    url = f'/api/appointments/professionals/{professional.pk}/schedules/{tuesday.pk}/'

    response = client.put(url, {'day_of_week': 0}, format='json')

    assert response.status_code == 400
    assert response.data['day_of_week'] == [DAY_TAKEN]
    # Changing its own hours, without moving it, is fine
    response = client.put(url, {'day_of_week': 1, 'end_time': '12:00'}, format='json')
    assert response.status_code == 200
