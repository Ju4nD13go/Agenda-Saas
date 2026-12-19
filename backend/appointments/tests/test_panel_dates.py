"""A wrong date in the agenda or the reports gets a clear answer, not a server error."""

import pytest
from rest_framework.test import APIClient

from core.factories import BusinessFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner():
    client = APIClient()
    client.force_authenticate(BusinessFactory().owner)
    return client


@pytest.mark.parametrize(
    ('url', 'params'),
    [
        ('/api/appointments/panel/', {'date': 'mañana'}),
        ('/api/appointments/panel/', {'date': '2027-02-30'}),
        ('/api/appointments/reports/', {'date_from': 'xx'}),
        ('/api/appointments/reports/', {'date_to': '15/01/2027'}),
    ],
)
def test_wrong_date(url, params, owner):
    response = owner.get(url, params)
    assert response.status_code == 400
    assert 'AAAA-MM-DD' in response.data['error']


def test_right_dates_still_work(owner):
    assert owner.get('/api/appointments/panel/', {'date': '2027-01-15'}).status_code == 200
    params = {'date_from': '2027-01-01', 'date_to': '2027-01-31'}
    assert owner.get('/api/appointments/reports/', params).status_code == 200
