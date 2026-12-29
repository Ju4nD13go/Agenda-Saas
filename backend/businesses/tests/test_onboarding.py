"""The first step of the guided setup: the business, its first services and the owner as
the first professional, all in one request (so a weak phone signal never leaves half a
business behind)."""

from decimal import Decimal
from unittest import mock

import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from businesses.models import Business, Membership, Professional, Service
from core.factories import BusinessFactory, ProfessionalFactory, ServiceFactory, UserFactory

pytestmark = pytest.mark.django_db

STARTER = [
    {'name': 'Corte clásico', 'duration_minutes': 30, 'price': 25000},
    {'name': 'Corte + barba', 'duration_minutes': 45, 'price': 35000},
]


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def create(user, **data):
    return client_for(user).post('/api/businesses/', data, format='json')


def test_one_request_leaves_the_business_ready_to_take_bookings():
    user = UserFactory()

    response = create(
        user,
        name='Barbería La Esquina',
        phone='300 123 4567',
        services=STARTER,
        owner_attends=True,
    )

    assert response.status_code == 201
    business = Business.objects.get()
    assert response.data['slug'] == business.slug == 'barberia-la-esquina'
    # Saved like the clients' phones: 10 digits, a wa.me link away
    assert business.phone == '3001234567'
    assert Membership.objects.get(user=user).role == 'owner'
    assert [(s.name, s.duration_minutes, s.price) for s in business.services.order_by('pk')] == [
        ('Corte clásico', 30, Decimal('25000')),
        ('Corte + barba', 45, Decimal('35000')),
    ]
    # The owner cuts hair too: they are the first professional, offering every service
    professional = Professional.objects.get(user=user)
    assert professional.business == business
    assert set(professional.services.all()) == set(business.services.all())
    # …and stays the owner
    assert Membership.objects.get(user=user).role == 'owner'


def test_an_owner_who_does_not_attend_is_not_a_professional():
    user = UserFactory()

    response = create(user, name='Spa Calma', services=STARTER, owner_attends=False)

    assert response.status_code == 201
    assert Service.objects.count() == 2
    assert not Professional.objects.exists()


def test_without_services_or_owner_attends_it_works_as_before():
    user = UserFactory()

    response = create(user, name='Consultorio Vida')

    assert response.status_code == 201
    assert not Service.objects.exists()
    assert not Professional.objects.exists()


def test_a_wrong_service_creates_nothing():
    user = UserFactory()
    services = [*STARTER, {'name': 'Rápido', 'duration_minutes': 2, 'price': 5000}]

    response = create(user, name='Barbería Sol', services=services, owner_attends=True)

    assert response.status_code == 400
    assert response.data['services'][2]['duration_minutes'] == [
        'Un servicio dura al menos 5 minutos.'
    ]
    assert not Business.objects.exists()
    assert not Service.objects.exists()
    assert not Membership.objects.exists()


def test_a_price_cannot_be_negative():
    user = UserFactory()

    response = create(
        user, name='Barbería Sol', services=[{'name': 'Corte', 'duration_minutes': 30, 'price': -1}]
    )

    assert response.status_code == 400
    assert response.data['services'][0]['price'] == ['El precio no puede ser negativo.']


def test_at_most_20_services_to_start():
    user = UserFactory()
    services = [{'name': f'Servicio {n}', 'duration_minutes': 30, 'price': 1000} for n in range(21)]

    response = create(user, name='Barbería Sol', services=services)

    assert response.status_code == 400
    assert not Business.objects.exists()


def test_a_repeated_name_gets_its_own_link_instead_of_an_error():
    """Two «Barbería La Esquina» in different cities used to be a 500 (the slug repeated)."""
    BusinessFactory(name='Barbería La Esquina', slug='barberia-la-esquina')
    BusinessFactory(name='Barbería La Esquina', slug='barberia-la-esquina-2')

    response = create(UserFactory(), name='Barbería La Esquina')

    assert response.status_code == 201
    assert response.data['slug'] == 'barberia-la-esquina-3'


def test_a_name_without_letters_still_gets_a_link():
    first = create(UserFactory(), name='💈💈')
    second = create(UserFactory(), name='✂️')

    assert (first.data['slug'], second.data['slug']) == ('negocio', 'negocio-2')


def test_a_very_long_name_fits_the_link():
    response = create(UserFactory(), name='Peluquería ' + 'muy ' * 18 + 'bonita')

    assert response.status_code == 201
    assert len(response.data['slug']) <= 50
    assert not response.data['slug'].endswith('-')


def test_a_second_business_is_still_refused():
    business = BusinessFactory()

    response = create(business.owner, name='Otra', services=STARTER, owner_attends=True)

    assert response.status_code == 400
    assert response.data == {'error': 'Ya perteneces a un negocio.'}
    assert Business.objects.count() == 1
    assert not Service.objects.exists()


def test_a_former_professional_elsewhere_can_open_a_business_without_attending_yet():
    """Professional.user is unique: someone deactivated in another business keeps that row,
    so they can't be a professional in their own business yet (known debt in CLAUDE.md).
    The business is created anyway instead of failing."""
    old = ProfessionalFactory(is_active=False)  # keeps its staff membership, without access
    old_business = old.business

    response = create(old.user, name='Mi propio local', services=STARTER, owner_attends=True)

    assert response.status_code == 201
    old.refresh_from_db()
    assert old.business == old_business
    assert Membership.objects.get(user=old.user).business.name == 'Mi propio local'


@pytest.mark.parametrize(
    ('typed', 'saved'),
    [('+57 300-123 4567', '3001234567'), ('(601) 234 5678', '6012345678'), ('', '')],
)
def test_the_whatsapp_is_saved_with_its_ten_digits(typed, saved):
    response = create(UserFactory(), name='Barbería Sol', phone=typed)

    assert response.status_code == 201
    assert Business.objects.get().phone == saved


def test_a_whatsapp_that_is_not_a_number_is_explained():
    response = create(UserFactory(), name='Barbería Sol', phone='wa.me/573001234567?text=hola')

    assert response.status_code == 400
    assert response.data['phone'] == ['Escribe un número de 10 dígitos, como 300 123 4567.']
    assert not Business.objects.exists()


def test_what_the_client_cannot_choose_is_ignored():
    """The owner, the link and the ids come from the server, never from the request (rule 1)."""
    other = BusinessFactory(slug='ajena')
    other_service = ServiceFactory(business=other, name='Ajeno')
    user = UserFactory()

    response = create(
        user,
        name='Barbería Sol',
        owner=other.owner.pk,
        slug='ajena-2',
        id=other.pk,
        services=[{**STARTER[0], 'business': other.pk, 'id': other_service.pk}],
    )

    assert response.status_code == 201
    business = Business.objects.get(pk=response.data['id'])
    assert (business.owner, business.slug) == (user, 'barberia-sol')
    assert business.pk != other.pk
    assert list(business.services.values_list('name', flat=True)) == ['Corte clásico']
    other_service.refresh_from_db()
    assert (other_service.business, other_service.name) == (other, 'Ajeno')


def test_a_link_taken_a_moment_ago_tries_the_next_number():
    """Two people open «Barbería Sol» at the same instant: the second gets «-2», not a 500."""
    BusinessFactory(slug='barberia-sol')
    with mock.patch(
        'businesses.serializers.free_slug', side_effect=['barberia-sol', 'barberia-sol-2']
    ):
        response = create(UserFactory(), name='Barbería Sol')

    assert response.status_code == 201
    assert response.data['slug'] == 'barberia-sol-2'


def test_a_failure_halfway_leaves_nothing_behind():
    user = UserFactory()
    client = client_for(user)
    with (
        mock.patch.object(Professional.objects, 'create', side_effect=IntegrityError('boom')),
        pytest.raises(IntegrityError),
    ):
        client.post(
            '/api/businesses/',
            {'name': 'Barbería Sol', 'services': STARTER, 'owner_attends': True},
            format='json',
        )

    assert not Business.objects.exists()
    assert not Service.objects.exists()
    assert not Membership.objects.filter(user=user).exists()


def test_a_negative_price_cannot_be_saved_even_from_the_admin():
    with pytest.raises(IntegrityError):
        ServiceFactory(price=-1)
