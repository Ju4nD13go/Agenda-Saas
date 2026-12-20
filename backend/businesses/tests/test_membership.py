"""Who belongs to which business: one membership per person (owner or staff)."""

import importlib

import pytest
from django.apps import apps
from rest_framework.test import APIClient

from businesses.models import Business, Membership, Professional
from core.factories import BusinessFactory, ProfessionalFactory, UserFactory

pytestmark = pytest.mark.django_db

backfill = importlib.import_module('businesses.migrations.0007_backfill_memberships')


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_creating_a_business_makes_you_its_owner():
    user = UserFactory()
    response = client_for(user).post('/api/businesses/', {'name': 'Barbería Sol'}, format='json')
    assert response.status_code == 201
    membership = Membership.objects.get(user=user)
    assert membership.role == 'owner'
    assert membership.business.name == 'Barbería Sol'


def test_a_second_business_gets_a_clear_answer_instead_of_an_error():
    business = BusinessFactory()
    response = client_for(business.owner).post(
        '/api/businesses/', {'name': 'Otra barbería'}, format='json'
    )
    assert response.status_code == 400
    assert response.data == {'error': 'Ya perteneces a un negocio.'}
    assert Business.objects.count() == 1


def test_staff_cannot_create_a_business():
    professional = ProfessionalFactory()
    response = client_for(professional.user).post(
        '/api/businesses/', {'name': 'Mi propio local'}, format='json'
    )
    assert response.status_code == 400


def test_adding_a_professional_makes_them_staff():
    business = BusinessFactory()
    newcomer = UserFactory()
    response = client_for(business.owner).post(
        '/api/businesses/me/professionals/', {'email': newcomer.email}, format='json'
    )
    assert response.status_code == 201
    membership = Membership.objects.get(user=newcomer)
    assert (membership.business, membership.role) == (business, 'staff')


def test_the_owner_of_another_business_cannot_be_added():
    mine, theirs = BusinessFactory(), BusinessFactory()
    response = client_for(mine.owner).post(
        '/api/businesses/me/professionals/', {'email': theirs.owner.email}, format='json'
    )
    assert response.status_code == 400
    assert not Professional.objects.filter(user=theirs.owner).exists()


def test_the_owner_can_add_themselves_as_a_professional():
    """A barber who owns the shop also cuts hair; they stay the owner."""
    business = BusinessFactory()
    response = client_for(business.owner).post(
        '/api/businesses/me/professionals/', {'email': business.owner.email}, format='json'
    )
    assert response.status_code == 201
    assert Membership.objects.get(user=business.owner).role == 'owner'


def test_migration_gives_owners_and_professionals_their_membership():
    business = BusinessFactory()
    staff = ProfessionalFactory(business=business)
    owner_also_works = ProfessionalFactory(business=business, user=business.owner)
    Membership.objects.all().delete()

    backfill.create_memberships(apps, None)

    assert Membership.objects.get(user=business.owner).role == 'owner'
    assert Membership.objects.get(user=staff.user).role == 'staff'
    assert Membership.objects.filter(user=owner_also_works.user).count() == 1


def test_migration_stops_when_someone_belongs_to_two_businesses():
    first = BusinessFactory()
    ProfessionalFactory(business=BusinessFactory(), user=first.owner)
    Membership.objects.all().delete()

    with pytest.raises(RuntimeError, match=str(first.owner.pk)):
        backfill.create_memberships(apps, None)
