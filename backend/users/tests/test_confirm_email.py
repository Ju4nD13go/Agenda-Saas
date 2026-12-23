"""A new account gets an email to confirm the address is real. Until then the panel shows a
friendly reminder; nothing is blocked.

Confirming needs the account's own session and a tap on a button: having the inbox is not
enough. Otherwise whoever controls a mistyped address (gmial.com) could confirm it and then
take the account with "¿Olvidaste tu contraseña?"."""

import datetime as dt
import re

import pytest
from django.conf import settings
from django.core import signing
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from businesses.models import Invitation
from core.factories import BusinessFactory, UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = '-'.join(['tijeras', 'y', 'peine', '42'])
CONFIRM, RESEND, ME = (
    '/api/users/confirm-email/',
    '/api/users/me/confirm-email/resend/',
    '/api/users/me/',
)
LINK = re.compile(r'/confirmar-correo/(?P<token>[\w:-]+)')


def token_in(message):
    match = LINK.search(message.body)
    assert match, message.body
    return match.group('token')


def confirm(token, user=None):
    """As `user`, or with no session at all."""
    client = logged_in(user) if user is not None else APIClient()
    return client.post(CONFIRM, {'token': token}, format='json')


def logged_in(user):
    # A real token: each request reads the account from the database, as in production
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(user).access_token}')
    return client


def register(email='ana@example.com'):
    return APIClient().post(
        '/api/users/register/',
        {'email': email, 'password': PASSWORD, 'first_name': 'Ana', 'last_name': 'Ríos'},
        format='json',
    )


@pytest.fixture
def ana(mailoutbox):
    assert register().status_code == 201
    from users.models import User

    return User.objects.get(email='ana@example.com')


def test_signing_up_sends_the_confirmation_email(ana, mailoutbox):
    assert [m.to for m in mailoutbox] == [['ana@example.com']]
    message = mailoutbox[0]
    assert 'confirma' in message.subject.lower()
    assert message.body.count(settings.FRONTEND_URL + '/confirmar-correo/') == 1
    assert 'html' in message.alternatives[0][1]
    assert ana.email_verified_at is None


def test_the_link_confirms_the_email(ana, mailoutbox):
    response = confirm(token_in(mailoutbox[0]), ana)

    assert response.status_code == 200
    assert response.data['message'] == '¡Listo! Tu correo está confirmado.'
    ana.refresh_from_db()
    assert ana.email_verified_at is not None


def test_opening_the_link_twice_is_fine(ana, mailoutbox):
    token = token_in(mailoutbox[0])
    confirm(token, ana)
    ana.refresh_from_db()
    first = ana.email_verified_at

    again = confirm(token, ana)

    assert again.status_code == 200
    assert again.data['message'] == 'Tu correo ya estaba confirmado.'
    ana.refresh_from_db()
    assert ana.email_verified_at == first


def test_the_link_expires_after_three_days(ana, mailoutbox, monkeypatch):
    token = token_in(mailoutbox[0])
    real_loads = signing.loads
    # Pretend the link was opened 3 days and a minute later
    monkeypatch.setattr(
        'users.tokens.signing.loads',
        lambda value, **kw: real_loads(value, **{**kw, 'max_age': -60}),
    )
    response = confirm(token, ana)

    assert response.status_code == 400
    assert response.data['error'] == 'Este enlace ya no sirve. Pide uno nuevo desde tu cuenta.'


def test_a_link_for_an_old_email_does_not_confirm_the_new_one(ana, mailoutbox):
    token = token_in(mailoutbox[0])
    ana.email = 'ana.nueva@example.com'
    ana.save()

    assert confirm(token, ana).status_code == 400
    ana.refresh_from_db()
    assert ana.email_verified_at is None


@pytest.mark.parametrize('token', ['nada', '', 'a:b:c', 'eyJ1IjoxfQ:1abc:firma'])
def test_made_up_links_do_nothing(ana, token):
    assert confirm(token, ana).status_code == 400


def test_me_says_whether_the_email_is_confirmed(ana, mailoutbox):
    client = logged_in(ana)
    assert client.get(ME).data['email_verified'] is False

    confirm(token_in(mailoutbox[0]), ana)

    assert client.get(ME).data['email_verified'] is True


def test_the_reminder_can_send_the_email_again(ana, mailoutbox):
    response = logged_in(ana).post(RESEND)

    assert response.status_code == 200
    assert len(mailoutbox) == 2
    assert confirm(token_in(mailoutbox[1]), ana).status_code == 200


def test_sending_again_has_a_limit(ana, mailoutbox):
    client = logged_in(ana)
    codes = [client.post(RESEND).status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]


def test_sending_again_also_has_a_daily_limit(ana, mailoutbox, monkeypatch):
    from users.views import ConfirmEmailResendDailyThrottle, ConfirmEmailResendThrottle

    monkeypatch.setattr(
        ConfirmEmailResendThrottle, 'THROTTLE_RATES', {'email_confirm_resend': '100/hour'}
    )
    monkeypatch.setattr(
        ConfirmEmailResendDailyThrottle, 'THROTTLE_RATES', {'email_confirm_resend_day': '2/day'}
    )
    client = logged_in(ana)
    assert [client.post(RESEND).status_code for _ in range(3)] == [200, 200, 429]


def test_a_link_changed_to_point_at_another_account_does_nothing(ana, mailoutbox):
    other = UserFactory(email='bruno@example.com', email_verified_at=None)
    data, timestamp, signature = token_in(mailoutbox[0]).split(':')
    forged = signing.b64_encode(
        signing.b64_decode(data.encode()).replace(b'"u":%d' % ana.pk, b'"u":%d' % other.pk)
    ).decode()

    assert confirm(f'{forged}:{timestamp}:{signature}', other).status_code == 400
    other.refresh_from_db()
    assert other.email_verified_at is None


def test_nothing_is_sent_again_once_confirmed(ana, mailoutbox):
    confirm(token_in(mailoutbox[0]), ana)
    response = logged_in(ana).post(RESEND)

    assert response.status_code == 200
    assert response.data['message'] == 'Tu correo ya estaba confirmado.'
    assert len(mailoutbox) == 1


def test_sending_again_needs_a_session():
    assert APIClient().post(RESEND).status_code == 401


def test_joining_a_team_with_a_new_account_also_asks_to_confirm(
    mailoutbox, django_capture_on_commit_callbacks
):
    business = BusinessFactory()
    with django_capture_on_commit_callbacks(execute=True):
        sent = logged_in(business.owner).post(
            '/api/businesses/me/invitations/',
            {'name': 'Pedro', 'email': 'pedro@example.com'},
            format='json',
        )
    token = sent.data['link'].rsplit('/', 1)[-1]

    with django_capture_on_commit_callbacks(execute=True):
        joined = APIClient().post(
            f'/api/invitations/{token}/accept/',
            {'first_name': 'Pedro', 'password': PASSWORD},
            format='json',
        )

    assert joined.status_code == 201
    assert Invitation.objects.get().accepted_at is not None
    assert [m.to for m in mailoutbox][-1] == ['pedro@example.com']
    assert LINK.search(mailoutbox[-1].body)


def test_confirming_has_a_limit_per_visitor(ana, monkeypatch):
    from users.views import ConfirmEmailThrottle

    monkeypatch.setattr(ConfirmEmailThrottle, 'THROTTLE_RATES', {'email_confirm': '2/hour'})
    assert [confirm('x', ana).status_code for _ in range(3)] == [400, 400, 429]


# --- Having the inbox is not enough --------------------------------------------------------


def test_confirming_needs_a_session(ana, mailoutbox):
    """A link scanner, or whoever reads the inbox, confirms nothing by opening the link."""
    assert confirm(token_in(mailoutbox[0])).status_code == 401
    ana.refresh_from_db()
    assert ana.email_verified_at is None


def test_another_account_cannot_confirm_it(ana, mailoutbox):
    bruno = UserFactory(email='bruno@example.com', email_verified_at=None)

    response = confirm(token_in(mailoutbox[0]), bruno)

    assert response.status_code == 400
    assert response.data['code'] == 'other_account'  # the page offers to switch accounts
    assert response.data['error'] == (
        'Este enlace es de otra cuenta. Cierra sesión y entra con la cuenta que quieres confirmar.'
    )
    ana.refresh_from_db()
    bruno.refresh_from_db()
    assert ana.email_verified_at is None
    assert bruno.email_verified_at is None


def test_a_mistyped_email_does_not_hand_over_the_account(mailoutbox, settings):
    """The whole attack: Ana signs up as ana@gmial.com by mistake. Whoever owns gmial.com
    reads every email we send there, but has no password and no session."""
    from users.models import User

    settings.SUPPORT_WHATSAPP = '573001234567'
    assert register('ana@gmial.com').status_code == 201
    token = token_in(mailoutbox[0])

    # They open the confirmation link: nothing happens without Ana's session
    assert confirm(token).status_code == 401
    # They ask for a new password: the email has no link, only a way to ask for help
    APIClient().post('/api/auth/password/forgot/', {'email': 'ana@gmial.com'}, format='json')
    assert '/recuperar-clave/' not in mailoutbox[-1].body
    assert 'wa.me/' in mailoutbox[-1].body

    ana = User.objects.get(email='ana@gmial.com')
    assert ana.email_verified_at is None
    login = APIClient().post(
        '/api/auth/token/', {'email': 'ana@gmial.com', 'password': PASSWORD}, format='json'
    )
    assert login.status_code == 200  # Ana still gets in with her password


def test_the_confirmation_link_lasts_three_days():
    from users import tokens

    assert tokens.VERIFICATION_LIFETIME == dt.timedelta(days=3)


# --- A new email starts unconfirmed ---------------------------------------------------------


def test_changing_the_email_takes_the_confirmation_away():
    """Wherever it changes (the admin, the app), the new address hasn't proved anything yet."""
    laura = UserFactory(email='laura@example.com')
    assert laura.email_verified_at is not None

    laura.email = 'laura@otro.com'
    laura.save()

    laura.refresh_from_db()
    assert laura.email_verified_at is None


def test_changing_the_email_with_update_fields_also_takes_it_away():
    laura = UserFactory(email='laura@example.com')
    laura.email = 'laura@otro.com'
    laura.save(update_fields=['email'])

    laura.refresh_from_db()
    assert laura.email_verified_at is None


def test_only_capital_letters_changing_keeps_it():
    laura = UserFactory(email='laura@example.com')
    laura.email = 'Laura@Example.com'
    laura.save()

    laura.refresh_from_db()
    assert laura.email_verified_at is not None


def test_saving_other_fields_keeps_it():
    laura = UserFactory(email='laura@example.com')
    laura.first_name = 'Laura María'
    laura.save()

    laura.refresh_from_db()
    assert laura.email_verified_at is not None
