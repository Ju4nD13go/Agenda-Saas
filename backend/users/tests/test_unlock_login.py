"""Too many wrong passwords on one email block it for a while, even with the right password.
With a confirmed email, a new-password link gets the person in; without one, support unlocks
it with `manage.py unlock_login`."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from core.factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = '-'.join(['tijeras', 'y', 'peine', '42'])


def log_in(email, password, n=0):
    return APIClient(REMOTE_ADDR=f'10.0.1.{n}').post(
        '/api/auth/token/', {'email': email, 'password': password}, format='json'
    )


def test_support_can_unlock_an_email(capsys):
    nora = UserFactory(email='nora@example.com', email_verified_at=None)
    nora.set_password(PASSWORD)
    nora.save()
    for n in range(10):
        log_in('nora@example.com', 'otra-clave-cualquiera', n)
    assert log_in('nora@example.com', PASSWORD, 99).status_code == 429

    call_command('unlock_login', 'Nora@Example.com ')

    assert log_in('nora@example.com', PASSWORD, 99).status_code == 200
    assert 'nora@example.com' in capsys.readouterr().out


def test_unlocking_an_email_without_an_account_says_so(capsys):
    call_command('unlock_login', 'nadie@example.com')
    assert 'No hay ninguna cuenta' in capsys.readouterr().out
