"""Rate limits count per visitor in a cache every server process shares."""

import pytest
from django.db import connection
from django.test import RequestFactory
from rest_framework.test import APIClient

from core import settings as project_settings
from users.session import LoginThrottle

WRONG = '-'.join(['clave', 'que', 'no', 'es', '1'])


def visitor(ip):
    return LoginThrottle().get_ident(RequestFactory().get('/', REMOTE_ADDR=ip))


def test_ipv4_addresses_count_one_by_one():
    assert visitor('203.0.113.5') == '203.0.113.5'
    assert visitor('203.0.113.5') != visitor('203.0.113.6')


def test_one_home_ipv6_connection_counts_as_one_visitor():
    """Homes and phones get a whole /64 of IPv6 addresses: changing the address inside it
    must not give a fresh limit."""
    assert visitor('2001:db8:1:2:aaaa::1') == visitor('2001:db8:1:2:bbbb:cccc:dddd:9')
    assert visitor('2001:db8:1:2::1') != visitor('2001:db8:1:3::1')


def test_ipv4_written_as_ipv6_is_still_one_ipv4_visitor():
    # Grouping these by /64 would put every IPv4 visitor in the same bucket
    assert visitor('::ffff:203.0.113.5') == '203.0.113.5'
    assert visitor('::ffff:203.0.113.5') != visitor('::ffff:203.0.113.6')


def test_anything_that_is_not_an_ip_shares_one_count():
    """A badly set proxy could pass along whatever the visitor wrote: each made-up value must
    not get a fresh limit, and a very long one must not break the cache key."""
    assert visitor('not-an-ip') == visitor('x' * 300) == visitor('')


@pytest.mark.django_db
def test_ipv6_neighbours_share_the_login_limit(monkeypatch):
    monkeypatch.setattr(LoginThrottle, 'THROTTLE_RATES', {'login': '1/hour'})

    def log_in(ip):
        return APIClient(REMOTE_ADDR=ip).post(
            '/api/auth/token/', {'email': 'x@example.com', 'password': WRONG}, format='json'
        )

    assert log_in('2001:db8::1').status_code == 401
    assert log_in('2001:db8::2').status_code == 429
    assert log_in('2001:db8:0:1::1').status_code == 401


def test_the_app_keeps_limits_in_the_database():
    """One count for every server process, and a deploy doesn't reset it (no Redis in the beta)."""
    cache = project_settings.CACHES['default']
    assert cache['BACKEND'] == 'django.core.cache.backends.db.DatabaseCache'
    # The default (300) would let an attack from many addresses push old counts out
    assert cache['OPTIONS']['MAX_ENTRIES'] >= 50_000


@pytest.mark.django_db
def test_limits_work_with_the_database_cache(settings, monkeypatch):
    settings.CACHES = project_settings.CACHES
    monkeypatch.setattr(LoginThrottle, 'THROTTLE_RATES', {'login': '1/hour'})
    client = APIClient(REMOTE_ADDR='10.9.9.9')

    codes = [
        client.post(
            '/api/auth/token/', {'email': 'laura@example.com', 'password': WRONG}, format='json'
        ).status_code
        for _ in range(2)
    ]

    assert codes == [401, 429]
    table = project_settings.CACHES['default']['LOCATION']
    with connection.cursor() as cursor:
        cursor.execute(f'SELECT cache_key FROM {table}')  # noqa: S608 (fixed name from settings)
        keys = [row[0] for row in cursor.fetchall()]
    assert keys
    assert not any('laura' in key for key in keys)
