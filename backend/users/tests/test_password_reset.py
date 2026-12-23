"""Someone who forgets their password gets it back by email, without anyone learning which
emails have an account."""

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
SAME_ANSWER = (
    'Si hay una cuenta con ese correo, te enviamos un enlace para crear una contraseña nueva.'
)


@pytest.fixture
def laura():
    user = UserFactory(email='laura@example.com', first_name='Laura', email_verified_at=None)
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


def test_the_answer_is_the_same_whether_the_account_exists_or_not(laura, mailoutbox):
    inactive = UserFactory(email='inactiva@example.com', is_active=False)

    answers = [forgot(email) for email in (laura.email, 'nadie@example.com', inactive.email)]

    assert {a.status_code for a in answers} == {200}
    assert {a.data['message'] for a in answers} == {SAME_ANSWER}
    assert [m.to for m in mailoutbox] == [['laura@example.com']]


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


def test_the_link_proves_the_email_is_real(laura, mailoutbox):
    forgot(laura.email)
    reset(*link_in(mailoutbox[0]))
    laura.refresh_from_db()
    assert laura.email_verified_at is not None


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


def test_deploy_check_wants_https_links(settings):
    from notifications.checks import links_use_https

    settings.FRONTEND_URL = 'http://agenda.example.com'
    assert [e.id for e in links_use_https(None)] == ['notifications.E002']
    settings.FRONTEND_URL = 'https://agenda.example.com'
    assert links_use_https(None) == []
