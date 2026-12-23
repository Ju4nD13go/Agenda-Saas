"""Logging in has a limit, so nobody can try passwords without end, and a person who hits it
can always get back in with "¿Olvidaste tu contraseña?"."""

import re

import pytest
from django.conf import settings
from django.core.cache import cache
from rest_framework.test import APIClient

from core.factories import UserFactory
from users.session import LoginEmailThrottle, LoginThrottle
from users.views import PasswordForgotThrottle

pytestmark = pytest.mark.django_db

PASSWORD = '-'.join(['tijeras', 'y', 'peine', '42'])
WRONG = '-'.join(['clave', 'que', 'no', 'es', '1'])
NEW = '-'.join(['navaja', 'y', 'espuma', '77'])
LINK = re.compile(r'/recuperar-clave/nueva#(?P<uid>[\w-]+)/(?P<token>[\w-]+)')
TOO_MANY = (
    'Hubo muchos intentos seguidos. Espera un rato o crea una contraseña nueva con '
    '«¿Olvidaste tu contraseña?».'
)


@pytest.fixture
def laura():
    user = UserFactory(email='laura@example.com')
    user.set_password(PASSWORD)
    user.save()
    return user


def log_in(email, password, ip='10.0.0.1'):
    return APIClient(REMOTE_ADDR=ip).post(
        '/api/auth/token/', {'email': email, 'password': password}, format='json'
    )


def test_the_login_limits():
    rates = settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']
    assert rates['login'] == '30/hour'  # per visitor
    assert rates['login_email'] == '10/hour'  # per account, from anywhere


def test_one_visitor_cannot_try_passwords_without_end(laura, monkeypatch):
    monkeypatch.setattr(LoginThrottle, 'THROTTLE_RATES', {'login': '3/hour'})

    codes = [log_in(f'p{n}@example.com', WRONG).status_code for n in range(4)]

    assert codes == [401, 401, 401, 429]
    assert log_in(laura.email, PASSWORD).status_code == 429


def test_one_account_cannot_be_tried_from_many_places(laura, monkeypatch):
    monkeypatch.setattr(LoginEmailThrottle, 'THROTTLE_RATES', {'login_email': '3/hour'})

    codes = [log_in(laura.email, WRONG, ip=f'10.0.0.{n}').status_code for n in range(4)]

    assert codes == [401, 401, 401, 429]
    # Capital letters and spaces don't make it a different account
    blocked = log_in(' Laura@Example.COM ', PASSWORD, ip='10.0.0.99')
    assert blocked.status_code == 429
    assert blocked.data == {'detail': TOO_MANY}


def test_other_accounts_still_log_in(laura, monkeypatch):
    monkeypatch.setattr(LoginEmailThrottle, 'THROTTLE_RATES', {'login_email': '2/hour'})
    ana = UserFactory(email='ana@example.com')
    ana.set_password(PASSWORD)
    ana.save()
    for _ in range(3):
        log_in(laura.email, WRONG)

    assert log_in(ana.email, PASSWORD).status_code == 200


def test_a_new_password_still_gets_you_in_when_logging_in_is_blocked(
    laura, monkeypatch, mailoutbox
):
    """Someone may block an email on purpose; the real person is never locked out."""
    monkeypatch.setattr(LoginEmailThrottle, 'THROTTLE_RATES', {'login_email': '2/hour'})
    for _ in range(3):
        log_in(laura.email, WRONG)
    assert log_in(laura.email, PASSWORD).status_code == 429

    APIClient().post('/api/auth/password/forgot/', {'email': laura.email}, format='json')
    uid, token = LINK.search(mailoutbox[-1].body).groups()
    response = APIClient().post(
        '/api/auth/password/reset/', {'uid': uid, 'token': token, 'password': NEW}, format='json'
    )

    assert response.status_code == 200
    assert response.data['access']


def test_the_limit_does_not_keep_the_email(laura):
    log_in(laura.email, WRONG)
    keys = list(cache._cache.keys())  # tests keep the limits in memory (see conftest.py)
    assert keys
    assert not any('laura' in key for key in keys)


def keys(scope):
    return [key for key in cache._cache.keys() if f'throttle_{scope}_' in key]


def test_right_passwords_never_use_up_the_limit_per_email(laura, monkeypatch):
    """Only wrong passwords count: logging in on the phone, the laptop and the shop's tablet
    never blocks you, and the count can't tell anyone when you last logged in."""
    monkeypatch.setattr(LoginEmailThrottle, 'THROTTLE_RATES', {'login_email': '2/hour'})

    codes = [log_in(laura.email, PASSWORD).status_code for _ in range(5)]

    assert codes == [200] * 5
    assert log_in(laura.email, WRONG).status_code == 401


def test_the_answer_does_not_say_how_long_to_wait(laura, monkeypatch):
    """A countdown would tell a stranger when the real person last tried."""
    monkeypatch.setattr(LoginEmailThrottle, 'THROTTLE_RATES', {'login_email': '1/hour'})
    log_in(laura.email, WRONG)

    blocked = log_in(laura.email, WRONG)

    assert blocked.status_code == 429
    assert 'Retry-After' not in blocked


def test_a_stopped_visitor_leaves_no_count_per_email(monkeypatch):
    """Otherwise one visitor could send thousands of made-up emails and fill the cache until it
    throws away everyone's counts."""
    monkeypatch.setattr(LoginThrottle, 'THROTTLE_RATES', {'login': '2/hour'})

    for n in range(20):
        log_in(f'nadie{n}@example.com', WRONG)

    assert len(keys('login_email')) == 2


def test_a_stopped_visitor_leaves_no_count_per_email_when_asking_for_links(monkeypatch):
    monkeypatch.setattr(PasswordForgotThrottle, 'THROTTLE_RATES', {'password_forgot': '1/hour'})
    client = APIClient(REMOTE_ADDR='10.0.0.7')

    for n in range(20):
        client.post('/api/auth/password/forgot/', {'email': f'nadie{n}@example.com'}, format='json')

    assert len(keys('password_forgot_email')) == 1


def test_the_limit_does_not_keep_the_ip(laura):
    log_in(laura.email, WRONG, ip='203.0.113.5')
    assert keys('login')
    assert not any('203.0.113' in key for key in cache._cache.keys())


def test_a_body_nested_thousands_of_times_is_refused():
    response = APIClient().post('/api/auth/token/', '[' * 100_000, content_type='application/json')
    assert response.status_code == 400
