import pytest

from core.factories import BusinessFactory, UserFactory

pytestmark = pytest.mark.django_db


def add_professional(api_client, email):
    api_client.force_authenticate(BusinessFactory().owner)
    return api_client.post('/api/businesses/me/professionals/', {'email': email}, format='json')


def test_professional_is_found_whatever_the_capitals(api_client):
    UserFactory(email='pedro@example.com')

    assert add_professional(api_client, 'Pedro@Example.com').status_code == 201


@pytest.mark.parametrize('email', [None, '', 123, ['a'], {'a': 1}, 'nadie@example.com'])
def test_unknown_or_malformed_email_is_not_found(api_client, email):
    assert add_professional(api_client, email).status_code == 404
