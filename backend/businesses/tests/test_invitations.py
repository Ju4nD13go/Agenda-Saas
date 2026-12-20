"""Professionals join a business only by accepting an invitation sent to their email."""

import datetime as dt
import threading

import pytest
from django.conf import settings
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from businesses.invitations import hash_token
from businesses.models import Invitation, Membership, Professional
from core.factories import BusinessFactory, ProfessionalFactory, ServiceFactory, UserFactory
from users.models import User

pytestmark = pytest.mark.django_db

PASSWORD = '-'.join(['tijeras', 'y', 'peine', '42'])


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


@pytest.fixture
def shop():
    business = BusinessFactory(name='Barbería Sol', owner=UserFactory(first_name='Ana'))
    business.owner_client = client_for(business.owner)
    return business


def invite(business, email='pedro@example.com', **extra):
    response = business.owner_client.post(
        '/api/businesses/me/invitations/', {'email': email, **extra}, format='json'
    )
    assert response.status_code == 201, response.data
    return response.data['link'].rsplit('/', 1)[-1], response.data


def accept_new(token, **overrides):
    data = {'first_name': 'Pedro', 'last_name': 'Gómez', 'password': PASSWORD, **overrides}
    return client_for().post(f'/api/invitations/{token}/accept/', data, format='json')


# --- Sending ------------------------------------------------------------------------------


def test_invitation_sends_an_email_with_the_link(
    shop, mailoutbox, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        token, data = invite(shop)

    assert data['link'] == f'{settings.FRONTEND_URL}/invitacion/{token}'
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ['pedro@example.com']
    assert 'Barbería Sol' in mailoutbox[0].subject
    assert data['link'] in mailoutbox[0].body


def test_only_a_hash_of_the_link_is_stored(shop):
    token, _ = invite(shop)
    invitation = Invitation.objects.get()
    assert invitation.token_hash == hash_token(token) != token
    assert token not in str(Invitation.objects.values().get())


def test_the_answer_never_tells_whether_the_person_has_an_account(shop):
    UserFactory(email='tiene@example.com')
    _, with_account = invite(shop, 'tiene@example.com')
    _, without_account = invite(shop, 'nadie@example.com')
    assert with_account.keys() == without_account.keys()


def test_email_is_saved_in_lowercase(shop):
    invite(shop, 'Pedro@Example.COM')
    assert Invitation.objects.get().email == 'pedro@example.com'


@pytest.mark.parametrize('email', ['', 'pedro', 'pedro@', None, ['a@b.co']])
def test_malformed_email_gets_a_clear_answer(shop, email):
    response = shop.owner_client.post(
        '/api/businesses/me/invitations/', {'email': email}, format='json'
    )
    assert response.status_code == 400
    assert not Invitation.objects.exists()


def test_someone_already_on_the_team_is_not_invited_again(shop):
    professional = ProfessionalFactory(business=shop)
    response = shop.owner_client.post(
        '/api/businesses/me/invitations/', {'email': professional.user.email}, format='json'
    )
    assert response.status_code == 400
    assert response.data == {'error': 'Esta persona ya está en tu equipo.'}


def test_inviting_again_replaces_the_old_link(shop):
    old, _ = invite(shop)
    new, _ = invite(shop)
    assert client_for().get(f'/api/invitations/{old}/').status_code == 404
    assert client_for().get(f'/api/invitations/{new}/').status_code == 200
    assert len(client_for(shop.owner).get('/api/businesses/me/invitations/').data) == 1


def test_resend_gives_a_new_link_and_the_old_one_stops_working(shop, mailoutbox):
    old, data = invite(shop)
    response = shop.owner_client.post(f'/api/businesses/me/invitations/{data["id"]}/resend/')
    assert response.status_code == 200
    new = response.data['link'].rsplit('/', 1)[-1]
    assert new != old
    assert client_for().get(f'/api/invitations/{old}/').status_code == 404
    assert accept_new(new).status_code == 201


def test_cancelled_invitation_cannot_be_used(shop):
    token, data = invite(shop)
    assert (
        shop.owner_client.delete(f'/api/businesses/me/invitations/{data["id"]}/').status_code == 204
    )
    assert accept_new(token).status_code == 404
    assert shop.owner_client.get('/api/businesses/me/invitations/').data == []


def test_pending_list_never_shows_links(shop):
    token, _ = invite(shop)
    listed = shop.owner_client.get('/api/businesses/me/invitations/')
    assert listed.status_code == 200
    assert [i['email'] for i in listed.data] == ['pedro@example.com']
    assert token not in listed.content.decode()


def test_only_own_active_services_are_attached(shop):
    mine = ServiceFactory(business=shop)
    other = ServiceFactory()
    response = shop.owner_client.post(
        '/api/businesses/me/invitations/',
        {'email': 'pedro@example.com', 'service_ids': [mine.pk, other.pk]},
        format='json',
    )
    assert response.status_code == 400
    assert not Invitation.objects.exists()


# --- Opening the link ----------------------------------------------------------------------


def test_link_shows_who_invites_and_whether_an_account_exists(shop):
    token, _ = invite(shop)
    response = client_for().get(f'/api/invitations/{token}/')
    assert response.status_code == 200
    assert response.data == {
        'business_name': 'Barbería Sol',
        'invited_by': 'Ana',
        'email': 'pedro@example.com',
        'has_account': False,
    }


def test_expired_link_gets_a_friendly_answer(shop):
    token, _ = invite(shop)
    Invitation.objects.update(expires_at=timezone.now() - dt.timedelta(seconds=1))
    response = client_for().get(f'/api/invitations/{token}/')
    assert response.status_code == 404
    assert 'ya no sirve' in response.data['error']


def test_links_last_seven_days(shop):
    invite(shop)
    invitation = Invitation.objects.get()
    lifetime = invitation.expires_at - invitation.created_at
    assert abs(lifetime - dt.timedelta(days=7)) < dt.timedelta(seconds=5)


def test_unknown_link():
    response = client_for().get('/api/invitations/no-existe/')
    assert response.status_code == 404


# --- Accepting -----------------------------------------------------------------------------


def test_new_person_creates_an_account_joins_and_is_logged_in(shop):
    service = ServiceFactory(business=shop)
    token, _ = invite(shop, service_ids=[service.pk])

    response = accept_new(token)

    assert response.status_code == 201
    assert response.data['access']
    assert response.cookies[settings.REFRESH_COOKIE_NAME]['httponly']
    user = User.objects.get(email='pedro@example.com')
    professional = Professional.objects.get(user=user)
    assert professional.business == shop
    assert list(professional.services.all()) == [service]
    assert Membership.objects.get(user=user).role == 'staff'
    assert client_for(user).get('/api/users/me/').data['role'] == 'staff'


def test_a_link_works_only_once(shop):
    token, _ = invite(shop)
    assert accept_new(token).status_code == 201
    assert accept_new(token, password=PASSWORD + 'x').status_code == 404


def test_weak_password_is_explained_and_nothing_is_created(shop):
    token, _ = invite(shop)
    response = accept_new(token, password='12345678')
    assert response.status_code == 400
    assert 'password' in response.data
    assert not User.objects.filter(email='pedro@example.com').exists()
    assert client_for().get(f'/api/invitations/{token}/').status_code == 200


def test_existing_account_must_be_logged_in_as_the_invited_email(shop):
    pedro = UserFactory(email='pedro@example.com')
    token, _ = invite(shop)

    anonymous = client_for().post(f'/api/invitations/{token}/accept/', {}, format='json')
    someone_else = client_for(UserFactory()).post(
        f'/api/invitations/{token}/accept/', {}, format='json'
    )
    himself = client_for(pedro).post(f'/api/invitations/{token}/accept/', {}, format='json')

    assert anonymous.status_code == someone_else.status_code == 403
    assert 'pedro@example.com' in anonymous.data['error']
    assert himself.status_code == 200
    assert Professional.objects.get(user=pedro).business == shop


def test_an_account_cannot_be_created_over_an_existing_one(shop):
    UserFactory(email='pedro@example.com')
    token, _ = invite(shop)
    assert accept_new(token).status_code == 403
    assert User.objects.filter(email='pedro@example.com').count() == 1


def test_someone_working_in_another_business_cannot_join(shop):
    elsewhere = ProfessionalFactory(user=UserFactory(email='pedro@example.com'))
    token, _ = invite(shop)
    response = client_for(elsewhere.user).post(
        f'/api/invitations/{token}/accept/', {}, format='json'
    )
    assert response.status_code == 400
    assert 'otro negocio' in response.data['error']
    elsewhere.refresh_from_db()
    assert elsewhere.business != shop


def test_a_former_team_member_comes_back_by_invitation(shop):
    former = ProfessionalFactory(business=shop, user=UserFactory(email='pedro@example.com'))
    former.is_active = False
    former.save()
    token, _ = invite(shop)

    response = client_for(former.user).post(f'/api/invitations/{token}/accept/', {}, format='json')

    assert response.status_code == 200
    former.refresh_from_db()
    assert former.is_active


def test_the_owner_can_accept_an_invitation_to_their_own_business(shop):
    """Same result as "Yo también atiendo"."""
    token, _ = invite(shop, shop.owner.email)
    response = client_for(shop.owner).post(f'/api/invitations/{token}/accept/', {}, format='json')
    assert response.status_code == 200
    assert Membership.objects.get(user=shop.owner).role == 'owner'


@pytest.mark.django_db(transaction=True)
def test_two_accepts_at_the_same_time_create_one_professional():
    business = BusinessFactory()
    pedro = UserFactory(email='pedro@example.com')
    owner = client_for(business.owner)
    link = owner.post(
        '/api/businesses/me/invitations/', {'email': pedro.email}, format='json'
    ).data['link']
    token = link.rsplit('/', 1)[-1]
    start = threading.Barrier(2, timeout=10)
    codes = []

    def tap():
        try:
            start.wait()
            response = client_for(pedro).post(
                f'/api/invitations/{token}/accept/', {}, format='json'
            )
            codes.append(response.status_code)
        finally:
            connection.close()

    taps = [threading.Thread(target=tap) for _ in range(2)]
    for thread in taps:
        thread.start()
    for thread in taps:
        thread.join()

    assert sorted(codes) == [200, 404]
    assert Professional.objects.filter(user=pedro).count() == 1


# --- Adding without an invitation ---------------------------------------------------------


def test_owner_adds_themselves_directly(shop):
    response = shop.owner_client.post(
        '/api/businesses/me/professionals/', {'email': shop.owner.email}, format='json'
    )
    assert response.status_code == 201


def test_anyone_else_needs_an_invitation(shop):
    stranger = UserFactory()
    for email in (stranger.email, 'nadie@example.com'):
        response = shop.owner_client.post(
            '/api/businesses/me/professionals/', {'email': email}, format='json'
        )
        assert response.status_code == 400
        assert response.data == {'error': 'Para sumar a otra persona, envíale una invitación.'}
    assert not Professional.objects.filter(user=stranger).exists()


# --- Only the owner of the business ------------------------------------------------------


def test_another_owner_cannot_see_resend_or_cancel(shop):
    _, data = invite(shop)
    other = client_for(BusinessFactory().owner)
    url = f'/api/businesses/me/invitations/{data["id"]}/'
    assert other.get('/api/businesses/me/invitations/').data == []
    assert other.post(url + 'resend/').status_code == 404
    assert other.delete(url).status_code == 404
    assert Invitation.objects.get().cancelled_at is None


def test_staff_cannot_invite(shop):
    staff = ProfessionalFactory(business=shop)
    response = client_for(staff.user).post(
        '/api/businesses/me/invitations/', {'email': 'x@example.com'}, format='json'
    )
    assert response.status_code == 403


# --- After review ------------------------------------------------------------------------


def test_expired_invitations_stay_listed_and_can_be_sent_again(shop):
    old, data = invite(shop)
    Invitation.objects.update(expires_at=timezone.now() - dt.timedelta(hours=1))

    listed = shop.owner_client.get('/api/businesses/me/invitations/').data
    response = shop.owner_client.post(f'/api/businesses/me/invitations/{data["id"]}/resend/')

    assert [i['email'] for i in listed] == ['pedro@example.com']
    assert response.status_code == 200
    assert accept_new(response.data['link'].rsplit('/', 1)[-1]).status_code == 201


def test_answered_invitation_cannot_be_resent_or_cancelled(shop):
    token, data = invite(shop)
    accept_new(token)
    url = f'/api/businesses/me/invitations/{data["id"]}/'
    assert shop.owner_client.post(url + 'resend/').status_code == 404
    assert shop.owner_client.delete(url).status_code == 404
    assert Invitation.objects.get().cancelled_at is None


def test_a_mail_problem_still_gives_the_owner_the_link(
    shop, monkeypatch, django_capture_on_commit_callbacks
):
    def broken(*args, **kwargs):
        raise RuntimeError('database hiccup after commit')

    monkeypatch.setattr('businesses.invitations.send_invitation', broken)
    with django_capture_on_commit_callbacks(execute=True):
        response = shop.owner_client.post(
            '/api/businesses/me/invitations/', {'email': 'pedro@example.com'}, format='json'
        )
    assert response.status_code == 201
    assert '/invitacion/' in response.data['link']


def test_long_names_are_cut_in_the_subject(mailoutbox, django_capture_on_commit_callbacks):
    business = BusinessFactory(name='Barbería ' * 11, owner=UserFactory(first_name='Ana'))
    with django_capture_on_commit_callbacks(execute=True):
        invite_as(business, 'pedro@example.com')
    assert len(mailoutbox[0].subject) < 110


def invite_as(business, email):
    return client_for(business.owner).post(
        '/api/businesses/me/invitations/', {'email': email}, format='json'
    )


def test_email_with_accents_is_refused_when_inviting(shop):
    response = shop.owner_client.post(
        '/api/businesses/me/invitations/', {'email': 'pedró@example.com'}, format='json'
    )
    assert response.status_code == 400
    assert not Invitation.objects.exists()


def test_an_owner_cannot_send_unlimited_invitations(shop, monkeypatch):
    from businesses.views import InvitationSendThrottle

    monkeypatch.setattr(InvitationSendThrottle, 'THROTTLE_RATES', {'invitations_sent': '2/day'})
    codes = [invite_as(shop, f'p{n}@example.com').status_code for n in range(3)]
    assert codes == [201, 201, 429]
    assert shop.owner_client.get('/api/businesses/me/invitations/').status_code == 200


def test_a_made_up_forwarded_ip_does_not_dodge_the_limit(shop, monkeypatch):
    from businesses.views import InvitationAcceptThrottle

    monkeypatch.setattr(InvitationAcceptThrottle, 'THROTTLE_RATES', {'invitation_accept': '2/hour'})
    codes = [
        client_for()
        .post(
            '/api/invitations/nada/accept/', {}, format='json', HTTP_X_FORWARDED_FOR=f'10.0.0.{n}'
        )
        .status_code
        for n in range(3)
    ]
    assert codes[-1] == 429


def test_coming_back_keeps_services_when_the_invitation_has_none(shop):
    service = ServiceFactory(business=shop)
    former = ProfessionalFactory(business=shop, user=UserFactory(email='pedro@example.com'))
    former.services.add(service)
    former.is_active = False
    former.save()
    token, _ = invite(shop)

    client_for(former.user).post(f'/api/invitations/{token}/accept/', {}, format='json')

    assert list(former.services.all()) == [service]


@pytest.mark.django_db(transaction=True)
def test_two_invitations_to_the_same_email_at_once():
    business = BusinessFactory()
    start = threading.Barrier(2, timeout=10)
    codes = []

    def tap():
        try:
            start.wait()
            codes.append(invite_as(business, 'pedro@example.com').status_code)
        finally:
            connection.close()

    taps = [threading.Thread(target=tap) for _ in range(2)]
    for thread in taps:
        thread.start()
    for thread in taps:
        thread.join()

    assert codes == [201, 201]
    assert Invitation.objects.filter(cancelled_at__isnull=True).count() == 1


def test_old_invitations_are_forgotten_after_a_month(shop):
    from django.core.management import call_command

    invite(shop, 'vieja@example.com')
    invite(shop, 'nueva@example.com')
    Invitation.objects.filter(email='vieja@example.com').update(
        expires_at=timezone.now() - dt.timedelta(days=31)
    )

    call_command('prune_invitations')

    assert list(Invitation.objects.values_list('email', flat=True)) == ['nueva@example.com']
