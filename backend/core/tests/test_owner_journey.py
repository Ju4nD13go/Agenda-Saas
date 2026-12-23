"""End-to-end API journey: catches framework upgrades that break auth, forms or reports."""

import datetime as dt
import re

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

PASSWORD = 'una-clave-larga-123'


def register_and_login(email, mailoutbox):
    client = APIClient()
    data = {
        'email': email,
        'password': PASSWORD,
        'first_name': 'Laura',
        'last_name': 'Gómez',
    }
    assert client.post('/api/users/register/', data, format='json').status_code == 201

    tokens = client.post('/api/auth/token/', {'email': email, 'password': PASSWORD}, format='json')
    assert tokens.status_code == 200
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens.data["access"]}')

    # Confirms the email from the link, with the session open (needed to invite by email)
    token = re.search(r'/confirmar-correo/([\w:-]+)', mailoutbox[-1].body).group(1)
    assert (
        client.post('/api/users/confirm-email/', {'token': token}, format='json').status_code == 200
    )
    return client


def test_owner_sets_up_business_receives_booking_and_sees_report(mailoutbox):
    owner = register_and_login('laura@example.com', mailoutbox)
    visitor = APIClient()
    day = timezone.localdate() + dt.timedelta(days=7)

    business = owner.post('/api/businesses/', {'name': 'Barbería Sur'}, format='json')
    assert business.status_code == 201
    slug = business.data['slug']

    service = owner.post(
        '/api/businesses/me/services/',
        {'name': 'Corte', 'duration_minutes': 60, 'price': '25000.00'},
        format='json',
    )
    assert service.status_code == 201

    invitation = owner.post(
        '/api/businesses/me/invitations/',
        {'name': 'Pedro', 'email': 'pedro@example.com', 'service_ids': [service.data['id']]},
        format='json',
    )
    assert invitation.status_code == 201
    token = invitation.data['link'].rsplit('/', 1)[-1]
    joined = APIClient().post(
        f'/api/invitations/{token}/accept/',
        {'first_name': 'Pedro', 'last_name': 'Ruiz', 'password': PASSWORD},
        format='json',
    )
    assert joined.status_code == 201
    professional_id = owner.get('/api/businesses/me/professionals/').data[0]['id']

    schedule = owner.post(
        f'/api/appointments/professionals/{professional_id}/schedules/',
        {'day_of_week': day.weekday(), 'start_time': '09:00', 'end_time': '11:00'},
        format='json',
    )
    assert schedule.status_code == 201

    assert visitor.get(f'/api/appointments/public/{slug}/').status_code == 200
    booking = visitor.post(
        f'/api/appointments/public/{slug}/book/',
        {
            'professional_id': professional_id,
            'service_id': service.data['id'],
            'start_datetime': f'{day.isoformat()}T09:00:00',
            'client_name': 'Carlos Ruiz',
            'client_phone': '3001234567',
        },
        format='json',
    )
    assert booking.status_code == 201

    panel = owner.get('/api/appointments/panel/', {'date': day.isoformat()})
    assert [item['id'] for item in panel.data] == [booking.data['id']]

    completed = owner.put(
        f'/api/appointments/panel/{booking.data["id"]}/', {'status': 'completed'}, format='json'
    )
    assert completed.status_code == 200

    report = owner.get('/api/appointments/reports/')
    assert report.data['summary']['completed'] == 1
    assert report.data['revenue'] == {'total': 25000.0, 'currency': 'COP'}

    renewed = owner.post('/api/auth/token/refresh/')
    assert renewed.status_code == 200


def test_panel_requires_login():
    assert APIClient().get('/api/appointments/panel/').status_code == 401


def test_admin_login_page_loads(client):
    assert client.get('/admin/login/').status_code == 200
