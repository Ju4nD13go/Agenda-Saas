"""Someone who signed up with a mistyped email (gmial.com) corrects it from the panel, while
it is still unconfirmed. The password is asked again: a session left open on someone else's
computer is not enough to move the account to another address."""

import re

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from core.factories import UserFactory
from users.models import User

pytestmark = pytest.mark.django_db

PASSWORD = '-'.join(['tijeras', 'y', 'peine', '42'])
CHANGE, CONFIRM, RESEND = (
    '/api/users/me/email/',
    '/api/users/confirm-email/',
    '/api/users/me/confirm-email/resend/',
)
LINK = re.compile(r'/confirmar-correo/(?P<token>[\w:-]+)')


def logged_in(user, ip='127.0.0.1'):
    client = APIClient(REMOTE_ADDR=ip)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(user).access_token}')
    return client


def change(user, email, password=PASSWORD):
    return logged_in(user).post(CHANGE, {'email': email, 'password': password}, format='json')


def token_in(message):
    return LINK.search(message.body).group('token')


@pytest.fixture
def ana(mailoutbox):
    response = APIClient().post(
        '/api/users/register/',
        {'email': 'ana@gmial.com', 'password': PASSWORD, 'first_name': 'Ana'},
        format='json',
    )
    assert response.status_code == 201
    return User.objects.get(email='ana@gmial.com')


def test_a_mistyped_email_can_be_corrected(ana, mailoutbox):
    response = change(ana, 'ana@gmail.com')

    assert response.status_code == 200
    assert response.data == {
        'email': 'ana@gmail.com',
        'message': 'Listo. Te enviamos un enlace a ana@gmail.com para confirmarlo.',
    }
    ana.refresh_from_db()
    assert ana.email == 'ana@gmail.com'
    assert ana.email_verified_at is None
    assert mailoutbox[-1].to == ['ana@gmail.com']
    assert 'Confirma tu correo' in mailoutbox[-1].subject


def test_only_the_link_to_the_new_email_confirms_it(ana, mailoutbox):
    old_token = token_in(mailoutbox[0])
    change(ana, 'ana@gmail.com')
    new_token = token_in(mailoutbox[-1])

    assert logged_in(ana).post(CONFIRM, {'token': old_token}, format='json').status_code == 400
    assert logged_in(ana).post(CONFIRM, {'token': new_token}, format='json').status_code == 200


def test_she_logs_in_with_the_new_email(ana):
    change(ana, 'ana@gmail.com')

    def log_in(email):
        return APIClient().post(
            '/api/auth/token/', {'email': email, 'password': PASSWORD}, format='json'
        )

    assert log_in('ana@gmail.com').status_code == 200
    assert log_in('ana@gmial.com').status_code == 401


def test_the_panel_shows_the_new_email(ana):
    change(ana, 'ana@gmail.com')
    assert logged_in(ana).get('/api/users/me/').data['email'] == 'ana@gmail.com'


def test_the_email_is_saved_in_lowercase(ana):
    assert change(ana, 'Ana@Gmail.com ').status_code == 200
    ana.refresh_from_db()
    assert ana.email == 'ana@gmail.com'


@pytest.mark.parametrize('password', ['otra-clave-cualquiera', '', None])
def test_the_password_is_needed(ana, mailoutbox, password):
    data = {'email': 'ana@gmail.com'} | ({} if password is None else {'password': password})
    response = logged_in(ana).post(CHANGE, data, format='json')

    assert response.status_code == 400
    assert response.data['password']
    ana.refresh_from_db()
    assert ana.email == 'ana@gmial.com'
    assert len(mailoutbox) == 1  # only the first confirmation email


def test_a_wrong_password_is_explained(ana):
    response = change(ana, 'ana@gmail.com', password='otra-clave-cualquiera')
    assert response.data == {
        'password': ['Esa no es tu contraseña. Revísala e inténtalo de nuevo.']
    }


def test_a_confirmed_email_cannot_be_changed_here(mailoutbox):
    laura = UserFactory(email='laura@example.com')
    laura.set_password(PASSWORD)
    laura.save()

    response = change(laura, 'laura@otro.com')

    assert response.status_code == 400
    assert response.data['error'] == (
        'Tu correo ya está confirmado. Si necesitas cambiarlo, escríbenos por WhatsApp.'
    )
    laura.refresh_from_db()
    assert laura.email == 'laura@example.com'
    assert mailoutbox == []


def test_an_email_of_another_account_is_refused(ana, mailoutbox):
    UserFactory(email='bruno@example.com')

    response = change(ana, 'BRUNO@example.com')

    assert response.status_code == 400
    assert response.data == {
        'email': ['Ese correo ya es de otra cuenta. Revisa cómo lo escribiste.']
    }
    ana.refresh_from_db()
    assert ana.email == 'ana@gmial.com'


def test_the_other_account_is_named_only_with_the_right_password(ana):
    """Whoever only has the session can't use this to ask which emails have an account."""
    UserFactory(email='bruno@example.com')
    response = change(ana, 'bruno@example.com', password='otra-clave-cualquiera')
    assert set(response.data) == {'password'}


def test_the_same_email_is_explained(ana, mailoutbox):
    response = change(ana, 'ANA@gmial.com')

    assert response.status_code == 400
    assert response.data == {
        'email': ['Ese ya es tu correo. Si no te llega, toca «Enviarme el correo otra vez».']
    }
    assert len(mailoutbox) == 1


@pytest.mark.parametrize(
    ('email', 'message'),
    [
        ('ana-sin-arroba', 'Escribe un correo completo, como nombre@gmail.com.'),
        ('', 'Escribe tu correo.'),
        ('ana@gmaíl.com', 'Escribe el correo sin tildes ni letras especiales.'),
    ],
)
def test_a_badly_written_email_gets_a_hint(ana, email, message):
    response = change(ana, email)
    assert response.status_code == 400
    assert response.data['email'] == [message]


def test_two_accounts_taking_the_same_email_at_once(ana, monkeypatch):
    """The check passed for both; the database keeps one and the other gets the same answer."""
    UserFactory(email='bruno@example.com')
    monkeypatch.setattr('users.views.email_in_use', lambda email: False)

    response = change(ana, 'bruno@example.com')

    assert response.status_code == 400
    assert response.data == {
        'email': ['Ese correo ya es de otra cuenta. Revisa cómo lo escribiste.']
    }


def test_it_needs_a_session():
    response = APIClient().post(CHANGE, {'email': 'x@example.com'}, format='json')
    assert response.status_code == 401


def test_it_has_a_limit_per_hour(ana):
    """Each try checks the password and may send an email; per account, from anywhere."""
    codes = [
        logged_in(ana, f'10.0.2.{n}')
        .post(CHANGE, {'email': f'ana{n}@gmail.com', 'password': 'mala'}, format='json')
        .status_code
        for n in range(6)
    ]
    assert codes == [400] * 5 + [429]


def test_it_shares_the_daily_limit_with_sending_the_link_again(ana, monkeypatch):
    from users.views import ConfirmEmailResendDailyThrottle

    monkeypatch.setattr(
        ConfirmEmailResendDailyThrottle, 'THROTTLE_RATES', {'email_confirm_resend_day': '2/day'}
    )
    client = logged_in(ana)
    assert client.post(RESEND).status_code == 200
    assert (
        client.post(
            CHANGE, {'email': 'ana@gmail.com', 'password': PASSWORD}, format='json'
        ).status_code
        == 200
    )
    assert client.post(RESEND).status_code == 429


def test_confirming_at_the_same_moment_never_confirms_the_new_email(ana, monkeypatch):
    """The old link was confirmed while the change was on its way: the change is refused,
    instead of the new address inheriting a confirmation it never earned."""
    from django.utils import timezone

    def confirmed_meanwhile(email):
        User.objects.filter(pk=ana.pk).update(email_verified_at=timezone.now())
        return False

    monkeypatch.setattr('users.views.email_in_use', confirmed_meanwhile)

    response = change(ana, 'ana@gmail.com')

    assert response.status_code == 400
    assert 'ya está confirmado' in response.data['error']
    ana.refresh_from_db()
    assert ana.email == 'ana@gmial.com'


def test_the_old_email_is_told_without_showing_the_new_one(ana, mailoutbox, settings):
    """If it wasn't her, someone with her password moved the account: this is how she finds
    out, and the WhatsApp button is how she gets it back."""
    settings.SUPPORT_WHATSAPP = '573001234567'
    change(ana, 'ana@gmail.com')

    notice = next(m for m in mailoutbox if m.to == ['ana@gmial.com'] and 'cambió' in m.subject)
    assert 'ana@gmail.com' not in notice.body
    assert 'ana@gmail.com' not in notice.alternatives[0][0]
    assert 'https://wa.me/573001234567?text=' in notice.body


def test_nothing_is_told_when_nothing_changed(ana, mailoutbox):
    change(ana, 'ana@gmail.com', password='otra-clave-cualquiera')
    assert [m.to for m in mailoutbox] == [['ana@gmial.com']]  # only the first confirmation


def test_it_shares_the_sign_up_limit_per_visitor(ana, monkeypatch):
    """Each change emails a new address, like a sign-up: new accounts can't send our emails
    to strangers faster than signing up, or ask faster which emails have an account."""
    from users.views import RegisterThrottle

    monkeypatch.setattr(RegisterThrottle, 'THROTTLE_RATES', {'register': '2/hour'})
    # The sign-up in the fixture was the first one from this address
    assert change(ana, 'ana@gmail.com').status_code == 200
    assert change(ana, 'ana@hotmail.com').status_code == 429
