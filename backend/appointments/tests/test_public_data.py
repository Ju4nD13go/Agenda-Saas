"""The public booking page never shows the team's emails or phones (issue #9)."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from core.factories import BusinessFactory, ProfessionalFactory, ServiceFactory, UserFactory

pytestmark = pytest.mark.django_db


def public_page(business):
    url = reverse('public_business', kwargs={'business_slug': business.slug})
    return APIClient().get(url)


def test_public_page_has_no_team_emails_or_phones():
    business = BusinessFactory()
    pedro = UserFactory(first_name='Pedro', last_name='Ruiz', email='pedro.ruiz@example.com')
    ProfessionalFactory(business=business, user=pedro)

    response = public_page(business)
    assert response.status_code == 200
    text = response.content.decode()
    assert '@' not in text
    assert business.owner.email not in text
    professional = response.data['professionals'][0]
    assert professional['full_name'] == 'Pedro Ruiz'
    assert 'email' not in professional and 'phone' not in professional


def test_professional_without_a_name_does_not_fall_back_to_the_email():
    business = BusinessFactory()
    nameless = UserFactory(first_name='', last_name='', email='sin.nombre@example.com')
    ProfessionalFactory(business=business, user=nameless)

    professional = public_page(business).data['professionals'][0]
    assert professional['full_name'] == 'Profesional'


def test_owner_panel_still_shows_the_email():
    business = BusinessFactory()
    ProfessionalFactory(business=business, user=UserFactory(email='pedro.ruiz@example.com'))
    client = APIClient()
    client.force_authenticate(business.owner)

    response = client.get('/api/businesses/me/professionals/')
    assert response.status_code == 200
    assert response.data[0]['email'] == 'pedro.ruiz@example.com'


def test_only_active_services_of_the_same_business_are_listed():
    business = BusinessFactory()
    professional = ProfessionalFactory(business=business)
    cut = ServiceFactory(business=business, name='Corte')
    retired = ServiceFactory(business=business, name='Tinte', is_active=False)
    foreign = ServiceFactory(name='Servicio ajeno')
    professional.services.add(cut, retired, foreign)

    listed = public_page(business).data['professionals'][0]['services']
    assert [service['name'] for service in listed] == ['Corte']


def test_public_page_queries_do_not_grow_with_the_team(django_assert_max_num_queries):
    business = BusinessFactory()
    for _ in range(5):
        professional = ProfessionalFactory(business=business)
        professional.services.add(ServiceFactory(business=business))

    with django_assert_max_num_queries(5):
        assert public_page(business).status_code == 200


def test_public_page_shows_the_business_without_internal_details():
    """No sequential id (how many businesses exist) nor creation dates."""
    business = BusinessFactory(phone='3001234567')

    shown = public_page(business).data['business']

    assert shown['name'] == business.name
    assert shown['phone'] == '3001234567'  # the owner publishes it for clients to write
    assert not {'id', 'created_at', 'updated_at', 'is_active'} & set(shown)
