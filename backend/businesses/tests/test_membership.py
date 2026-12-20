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


@pytest.mark.django_db(transaction=True)
def test_two_create_requests_at_once_get_a_clear_answer(monkeypatch):
    """A double tap: both requests pass the check before either one saves."""
    import threading

    from django.db import connection

    from businesses.serializers import BusinessSerializer

    user = UserFactory()
    both_checked = threading.Barrier(2, timeout=10)
    original_save = BusinessSerializer.save

    def save_after_both_checked(self, **kwargs):
        both_checked.wait()
        return original_save(self, **kwargs)

    monkeypatch.setattr(BusinessSerializer, 'save', save_after_both_checked)
    answers = []

    def tap(name):
        try:
            response = client_for(user).post('/api/businesses/', {'name': name}, format='json')
            answers.append((response.status_code, response.data))
        finally:
            connection.close()

    taps = [threading.Thread(target=tap, args=(name,)) for name in ('Sol', 'Luna')]
    for thread in taps:
        thread.start()
    for thread in taps:
        thread.join()

    assert sorted(code for code, _ in answers) == [201, 400]
    assert {'error': 'Ya perteneces a un negocio.'} in [data for _, data in answers]
    assert Business.objects.count() == 1


def deactivate(professional):
    professional.is_active = False
    professional.save()


def test_a_deactivated_professional_can_open_their_own_business():
    professional = ProfessionalFactory()
    deactivate(professional)

    response = client_for(professional.user).post(
        '/api/businesses/', {'name': 'Mi propia barbería'}, format='json'
    )

    assert response.status_code == 201
    membership = Membership.objects.get(user=professional.user)
    assert (membership.role, membership.business.name) == ('owner', 'Mi propia barbería')
    professional.refresh_from_db()
    assert not professional.is_active  # their history stays with the old business


def test_adding_a_deactivated_professional_again_brings_them_back():
    professional = ProfessionalFactory()
    deactivate(professional)
    owner = client_for(professional.business.owner)

    response = owner.post(
        '/api/businesses/me/professionals/', {'email': professional.user.email}, format='json'
    )

    assert response.status_code == 200
    professional.refresh_from_db()
    assert professional.is_active
    assert client_for(professional.user).get('/api/appointments/panel/').status_code == 200


def test_owner_keeps_access_when_their_own_professional_profile_is_deactivated():
    business = BusinessFactory()
    deactivate(ProfessionalFactory(business=business, user=business.owner))
    assert client_for(business.owner).get('/api/appointments/reports/').status_code == 200


def test_a_business_has_one_owner():
    from django.db import IntegrityError

    business = BusinessFactory()
    with pytest.raises(IntegrityError):
        Membership.objects.create(user=UserFactory(), business=business, role='owner')


def test_migration_ignores_deactivated_professionals_elsewhere():
    first = BusinessFactory()
    deactivate(ProfessionalFactory(business=BusinessFactory(), user=first.owner))
    Membership.objects.all().delete()

    backfill.create_memberships(apps, None)

    assert Membership.objects.get(user=first.owner).business == first


def test_migration_can_be_undone():
    BusinessFactory()
    backfill.remove_memberships(apps, None)
    assert not Membership.objects.exists()
