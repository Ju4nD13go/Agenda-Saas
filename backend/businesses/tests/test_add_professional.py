import pytest

from core.factories import BusinessFactory, ServiceFactory, UserFactory

pytestmark = pytest.mark.django_db


def add_professional(api_client, email):
    api_client.force_authenticate(BusinessFactory().owner)
    return api_client.post('/api/businesses/me/professionals/', {'email': email}, format='json')


def test_professional_is_found_whatever_the_capitals(api_client):
    UserFactory(email='pedro@example.com')

    assert add_professional(api_client, 'Pedro@Example.com').status_code == 201


@pytest.mark.parametrize('email', [None, '', 123, ['a'], {'a': 1}, 'nadie@example.com'])
def test_unknown_or_malformed_email_gets_a_clear_answer(api_client, email):
    response = add_professional(api_client, email)
    assert response.status_code == 400
    assert 'No pudimos agregar a esta persona' in response.data['error']


def test_body_that_is_not_an_object(api_client):
    api_client.force_authenticate(BusinessFactory().owner)
    response = api_client.post('/api/businesses/me/professionals/', ['x'], format='json')
    assert response.status_code == 400


def test_inactive_service_cannot_be_assigned(api_client):
    business = BusinessFactory()
    retired = ServiceFactory(business=business, is_active=False)
    UserFactory(email='pedro@example.com')
    api_client.force_authenticate(business.owner)
    response = api_client.post(
        '/api/businesses/me/professionals/',
        {'email': 'pedro@example.com', 'service_ids': [retired.pk]},
        format='json',
    )
    assert response.status_code == 400
