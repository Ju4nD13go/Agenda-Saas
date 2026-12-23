"""Someone who forgets their password gets it back by email, without anyone learning which
emails have an account. Only a confirmed email can do it: an unconfirmed one may belong to
someone else (a typo like gmial.com), so it gets a way to ask for help instead."""

import datetime as dt
import re

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from core.factories import UserFactory

pytestmark = pytest.mark.django_db

OLD = '-'.join(['tijeras', 'y', 'peine', '42'])
NEW = '-'.join(['navaja', 'y', 'espuma', '77'])
FORGOT, RESET = '/api/auth/password/forgot/', '/api/auth/password/reset/'
LINK = re.compile(r'/recuperar-clave/nueva#(?P<uid>[\w-]+)/(?P<token>[\w-]+)')
SAME_ANSWER = 'Si hay una cuenta con ese correo, te enviamos un correo con los pasos para entrar.'
SUPPORT = '573001234567'


@pytest.fixture
def laura():
    """Her email is confirmed."""
    user = UserFactory(email='laura@example.com', first_name='Laura')
    user.set_password(OLD)
    user.save()
    return user


@pytest.fixture
def nora(settings):
    """She never confirmed her email."""
    settings.SUPPORT_WHATSAPP = SUPPORT
    user = UserFactory(email='nora@example.com', first_name='Nora', email_verified_at=None)
    user.set_password(OLD)
    user.save()
    return user


def forgot(email, client=None):
    return (client or APIClient()).post(FORGOT, {'email': email}, format='json')


def link_in(message):
    match = LINK.search(message.body)
    assert match, message.body
    return match.group('uid'), match.group('token')


def reset(uid, token, password=NEW, client=None):
    return (client or APIClient()).post(
        RESET, {'uid': uid, 'token': token, 'password': password}, format='json'
    )


def log_in(email, password):
    return APIClient().post(
        '/api/auth/token/', {'email': email, 'password': password}, format='json'
    )


# --- Asking for the link ------------------------------------------------------------------


def test_the_answer_is_the_same_whether_the_account_exists_or_not(laura, nora, mailoutbox):
    inactive = UserFactory(email='inactiva@example.com', is_active=False)

    emails = (laura.email, nora.email, 'nadie@example.com', inactive.email)
    answers = [forgot(email) for email in emails]

    assert {a.status_code for a in answers} == {200}
    assert {a.data['message'] for a in answers} == {SAME_ANSWER}
    assert [m.to for m in mailoutbox] == [['laura@example.com'], ['nora@example.com']]


def test_the_email_brings_a_link_to_create_a_new_password(laura, mailoutbox):
    forgot('Laura@Example.com ')  # phone keyboards capitalize and add spaces

    message = mailoutbox[0]
    assert 'contraseña' in message.subject.lower()
    assert message.body.count(settings.FRONTEND_URL + '/recuperar-clave/') == 1
    assert 'html' in message.alternatives[0][1]
    assert '1 hora' in message.body


def test_the_queued_task_never_holds_the_link(laura, settings):
    from django_tasks_db.models import DBTaskResult

    settings.TASKS = {'default': {'BACKEND': 'django_tasks_db.DatabaseBackend'}}
    forgot(laura.email)

    task = DBTaskResult.objects.get()
    assert task.args_kwargs == {'args': [laura.pk], 'kwargs': {}}


def test_a_badly_written_email_gets_a_hint(mailoutbox):
    response = forgot('laura-sin-arroba')
    assert response.status_code == 400
    assert 'correo completo' in response.data['email'][0]
    assert mailoutbox == []


def test_nobody_can_flood_one_inbox(laura, mailoutbox):
    codes = [
        forgot(laura.email, APIClient(REMOTE_ADDR=f'10.0.0.{n}')).status_code for n in range(4)
    ]
    assert codes == [200, 200, 200, 429]
    assert len(mailoutbox) == 3


def test_the_limit_per_email_never_locks_the_real_person_out(laura, mailoutbox):
    """Whoever keeps asking for Laura's email, every link went to Laura's own inbox: the
    newest one still works, which is what the "wait" message tells her to use."""
    for n in range(4):
        forgot(laura.email, APIClient(REMOTE_ADDR=f'10.0.0.{n}'))

    assert len(mailoutbox) == 3
    uid, token = link_in(mailoutbox[-1])
    assert reset(uid, token).status_code == 200


def test_one_visitor_cannot_try_many_emails(monkeypatch):
    from users.views import PasswordForgotThrottle

    monkeypatch.setattr(PasswordForgotThrottle, 'THROTTLE_RATES', {'password_forgot': '2/hour'})
    codes = [forgot(f'p{n}@example.com').status_code for n in range(3)]
    assert codes == [200, 200, 429]


# --- Using the link -----------------------------------------------------------------------


def test_the_link_sets_the_new_password_and_opens_a_session(laura, mailoutbox):
    forgot(laura.email)
    response = reset(*link_in(mailoutbox[0]))

    assert response.status_code == 200
    assert set(response.data) == {'access'}
    assert response.cookies[settings.REFRESH_COOKIE_NAME]['httponly'] is True
    assert log_in(laura.email, NEW).status_code == 200
    assert log_in(laura.email, OLD).status_code == 401


def test_changing_the_password_closes_the_other_sessions(laura, mailoutbox):
    stolen = APIClient()
    stolen.post('/api/auth/token/', {'email': laura.email, 'password': OLD}, format='json')

    forgot(laura.email)
    reset(*link_in(mailoutbox[0]))

    assert stolen.post('/api/auth/token/refresh/').status_code == 401


def test_the_link_works_only_once(laura, mailoutbox):
    forgot(laura.email)
    uid, token = link_in(mailoutbox[0])
    reset(uid, token)

    again = reset(uid, token, password='-'.join(['otra', 'clave', 'larga', '99']))

    assert again.status_code == 400
    assert again.data['error'] == 'Este enlace ya no sirve. Pide uno nuevo.'


def test_the_link_expires_after_one_hour(laura, mailoutbox, monkeypatch):
    forgot(laura.email)
    uid, token = link_in(mailoutbox[0])
    # Django's generator counts in naive local time
    later = dt.datetime.now() + dt.timedelta(hours=1, minutes=1)
    monkeypatch.setattr(
        'django.contrib.auth.tokens.PasswordResetTokenGenerator._now', lambda self: later
    )
    assert reset(uid, token).status_code == 400


@pytest.mark.parametrize(
    ('uid', 'token'), [('nada', 'nada'), ('', ''), ('MTIz', '1-2'), ('Zm9v', 'c0ff-ee')]
)
def test_made_up_links_do_nothing(laura, uid, token):
    assert reset(uid, token).status_code == 400


def test_a_weak_password_is_explained(laura, mailoutbox):
    forgot(laura.email)
    response = reset(*link_in(mailoutbox[0]), password='12345678')

    assert response.status_code == 400
    assert response.data['password']
    assert log_in(laura.email, OLD).status_code == 200  # nothing changed


def test_a_password_like_the_name_is_refused(laura, mailoutbox):
    forgot(laura.email)
    assert reset(*link_in(mailoutbox[0]), password='laura@example').status_code == 400


# --- An email that was never confirmed ---------------------------------------------------


def test_an_unconfirmed_email_gets_help_instead_of_a_link(nora, mailoutbox):
    forgot(nora.email)

    message = mailoutbox[0]
    assert message.to == ['nora@example.com']
    assert '/recuperar-clave/' not in message.body
    assert '/recuperar-clave/' not in message.alternatives[0][0]
    assert f'https://wa.me/{SUPPORT}?text=' in message.body
    assert f'https://wa.me/{SUPPORT}?text=' in message.alternatives[0][0]
    assert 'no está confirmado' in message.body


def test_the_help_message_says_which_account_it_is(nora, mailoutbox):
    """Juan gets a WhatsApp that already names the account, so he knows whose it is."""
    from urllib.parse import parse_qs, urlparse

    forgot(nora.email)

    link = re.search(r'https://wa\.me/\S+', mailoutbox[0].body).group(0)
    assert 'nora@example.com' in parse_qs(urlparse(link).query)['text'][0]


def test_an_email_with_a_plus_reaches_whatsapp_intact(nora, mailoutbox):
    """In a URL a bare + turns into a space: it must travel encoded."""
    from urllib.parse import parse_qs, urlparse

    nora.email = 'nora+barberia@example.com'
    nora.save()
    forgot(nora.email)

    link = re.search(r'https://wa\.me/\S+', mailoutbox[0].body).group(0)
    assert '%2B' in link
    assert 'nora+barberia@example.com' in parse_qs(urlparse(link).query)['text'][0]


def test_without_a_support_number_the_help_email_still_goes_out(nora, mailoutbox, settings):
    settings.SUPPORT_WHATSAPP = ''
    forgot(nora.email)

    body = mailoutbox[0].body
    assert 'equipo de Agenda' in body
    assert 'wa.me' not in body
    assert '/recuperar-clave/' not in body


def test_an_old_link_cannot_open_an_unconfirmed_account(nora):
    """Links sent before this rule existed stop working too."""
    from users import tokens

    uid, token = tokens.password_reset_link(nora).split('#')[1].split('/')

    response = reset(uid, token)

    assert response.status_code == 400
    assert response.data['error'] == 'Este enlace ya no sirve. Pide uno nuevo.'
    assert log_in(nora.email, OLD).status_code == 200
    nora.refresh_from_db()
    assert nora.email_verified_at is None


def test_a_lost_help_email_marks_the_task_as_failed(nora, monkeypatch):
    from notifications.tasks import EmailNotSent, send_password_reset_email

    def resend_is_down(self, *args, **kwargs):
        raise ConnectionError('smtp down')

    monkeypatch.setattr('django.core.mail.EmailMultiAlternatives.send', resend_is_down)

    with pytest.raises(EmailNotSent):
        send_password_reset_email.call(nora.pk)


def test_the_email_is_chosen_when_it_goes_out(nora, mailoutbox):
    """Confirming between asking and sending gets the real link."""
    from django.utils import timezone

    from notifications.tasks import send_password_reset_email

    nora.email_verified_at = timezone.now()
    nora.save()
    send_password_reset_email.call(nora.pk)

    assert '/recuperar-clave/' in mailoutbox[0].body


def test_a_deactivated_account_cannot_use_an_old_link(laura, mailoutbox):
    forgot(laura.email)
    laura.is_active = False
    laura.save()
    assert reset(*link_in(mailoutbox[0])).status_code == 400


def test_using_links_has_a_limit_per_visitor(monkeypatch):
    from users.views import PasswordResetThrottle

    monkeypatch.setattr(PasswordResetThrottle, 'THROTTLE_RATES', {'password_reset': '2/hour'})
    assert [reset('x', 'y').status_code for _ in range(3)] == [400, 400, 429]


def test_the_answers_are_never_cached(laura):
    assert 'no-cache' in forgot(laura.email)['Cache-Control']
    assert 'no-cache' in reset('x', 'y')['Cache-Control']


def test_a_lost_email_marks_the_task_as_failed(laura, monkeypatch):
    from notifications.tasks import EmailNotSent, send_password_reset_email

    def resend_is_down(self, *args, **kwargs):
        raise ConnectionError('smtp down')

    monkeypatch.setattr('django.core.mail.EmailMultiAlternatives.send', resend_is_down)

    assert forgot(laura.email).status_code == 200  # the person still gets the same answer
    with pytest.raises(EmailNotSent) as failure:
        send_password_reset_email.call(laura.pk)
    assert 'recuperar-clave' not in str(failure.value)


def test_lookalike_letters_cannot_dodge_the_limit_per_email(laura, mailoutbox):
    # "ı" (dotless i) matches laura@ in the database, but would be a new email for the limit
    response = forgot('laura@examplı.com')
    assert response.status_code == 400
    assert response.data['email'] == ['Escribe el correo sin tildes ni letras especiales.']
    assert mailoutbox == []


def test_one_account_link_never_opens_another(laura, mailoutbox):
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    other = UserFactory(email='bruno@example.com')
    forgot(laura.email)
    _, token = link_in(mailoutbox[0])

    response = reset(urlsafe_base64_encode(force_bytes(other.pk)), token)

    assert response.status_code == 400
    assert log_in(laura.email, OLD).status_code == 200


def test_signing_up_has_a_limit_per_visitor(monkeypatch):
    from users.views import RegisterThrottle

    monkeypatch.setattr(RegisterThrottle, 'THROTTLE_RATES', {'register': '2/hour'})
    codes = [
        APIClient()
        .post(
            '/api/users/register/',
            {'email': f'n{n}@example.com', 'password': NEW, 'first_name': 'Ana'},
            format='json',
        )
        .status_code
        for n in range(3)
    ]
    assert codes == [201, 201, 429]


def test_deploy_check_wants_a_support_whatsapp(settings):
    from notifications.checks import support_whatsapp_is_set

    for number in ('', '3001234567', '57300123456789012'):
        settings.SUPPORT_WHATSAPP = number
        assert [e.id for e in support_whatsapp_is_set(None)] == ['notifications.E003'], number
    settings.SUPPORT_WHATSAPP = SUPPORT
    assert support_whatsapp_is_set(None) == []


def test_deploy_check_wants_https_links(settings):
    from notifications.checks import links_use_https

    settings.FRONTEND_URL = 'http://agenda.example.com'
    assert [e.id for e in links_use_https(None)] == ['notifications.E002']
    settings.FRONTEND_URL = 'https://agenda.example.com'
    assert links_use_https(None) == []
