"""Adding a professional without an invitation: only the owner themselves, or someone who
already accepted once and was deactivated. Everyone else gets an invitation."""

import pytest

from businesses.models import Membership
from core.factories import BusinessFactory, ProfessionalFactory, ServiceFactory

pytestmark = pytest.mark.django_db

USE_INVITATION = 'Para sumar a otra persona, envíale una invitación.'


def post(api_client, business, data):
    api_client.force_authenticate(business.owner)
    return api_client.post('/api/businesses/me/professionals/', data, format='json')


def test_owner_is_found_whatever_the_capitals(api_client):
    business = BusinessFactory()
    response = post(api_client, business, {'email': business.owner.email.upper()})
    assert response.status_code == 201


@pytest.mark.parametrize('email', [None, '', 123, ['a'], {'a': 1}, 'nadie@example.com'])
def test_any_other_email_is_told_to_send_an_invitation(api_client, email):
    response = post(api_client, BusinessFactory(), {'email': email})
    assert response.status_code == 400
    assert response.data == {'error': USE_INVITATION}


def test_body_that_is_not_an_object(api_client):
    api_client.force_authenticate(BusinessFactory().owner)
    response = api_client.post('/api/businesses/me/professionals/', ['x'], format='json')
    assert response.status_code == 400


def test_inactive_service_cannot_be_assigned(api_client):
    business = BusinessFactory()
    retired = ServiceFactory(business=business, is_active=False)
    response = post(
        api_client, business, {'email': business.owner.email, 'service_ids': [retired.pk]}
    )
    assert response.status_code == 400


def test_a_deactivated_team_member_can_be_added_back(api_client):
    former = ProfessionalFactory()
    former.is_active = False
    former.save()
    response = post(api_client, former.business, {'email': former.user.email})
    assert response.status_code == 200


def test_someone_who_left_to_open_their_own_business_cannot_be_switched_back_on(api_client):
    """Pedro was deactivated here and opened his own business: turning him back on would put
    his name on this booking page and give him appointments he never sees."""
    business = BusinessFactory()
    pedro = ProfessionalFactory(business=business, is_active=False)
    Membership.objects.filter(user=pedro.user).delete()
    BusinessFactory(owner=pedro.user)  # his own, with his owner membership
    api_client.force_authenticate(business.owner)

    response = api_client.put(
        f'/api/businesses/me/professionals/{pedro.pk}/', {'is_active': True}, format='json'
    )

    assert response.status_code == 400
    pedro.refresh_from_db()
    assert not pedro.is_active


def test_a_deactivated_professional_who_stayed_can_be_switched_back_on(api_client):
    business = BusinessFactory()
    pedro = ProfessionalFactory(business=business, is_active=False)  # keeps his membership
    api_client.force_authenticate(business.owner)

    response = api_client.put(
        f'/api/businesses/me/professionals/{pedro.pk}/', {'is_active': True}, format='json'
    )

    assert response.status_code == 200
    pedro.refresh_from_db()
    assert pedro.is_active
