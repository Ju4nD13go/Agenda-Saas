"""Rate limits count per visitor in a cache every server process shares."""

import datetime as dt

import pytest
from django.core.cache import cache
from django.db import connection
from django.test import RequestFactory
from django.utils import timezone
from rest_framework.test import APIClient

from core import settings as project_settings
from core.cache import CountersCache
from core.factories import BusinessFactory
from users.session import LoginEmailThrottle, LoginThrottle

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
    config = project_settings.CACHES['default']
    # A DatabaseCache that never throws away live counts (core/cache.py)
    assert config['BACKEND'] == 'core.cache.CountersCache'
    # Past this many rows, each new count first clears the ones that ran out
    assert config['OPTIONS']['MAX_ENTRIES'] >= 50_000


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


def tiny_database_cache(settings, entries):
    """The app's own cache, made small enough for a test to fill it."""
    settings.CACHES = {
        'default': {**project_settings.CACHES['default'], 'OPTIONS': {'MAX_ENTRIES': entries}}
    }


def cache_keys():
    table = project_settings.CACHES['default']['LOCATION']
    with connection.cursor() as cursor:
        cursor.execute(f'SELECT cache_key FROM {table}')  # noqa: S608 (fixed name from settings)
        return sorted(row[0] for row in cursor.fetchall())


@pytest.mark.django_db
def test_filling_the_cache_never_resets_a_limit(settings, monkeypatch):
    """When Django's database cache is full it throws away the first third of the keys in
    alphabetical order, whether they ran out or not. Someone with many addresses could open
    the public page until it fills up and wipe the count of wrong passwords on another
    person's email (release audit, week 3)."""
    tiny_database_cache(settings, entries=5)
    monkeypatch.setattr(LoginEmailThrottle, 'THROTTLE_RATES', {'login_email': '2/hour'})
    business = BusinessFactory()

    def log_in(ip):
        return APIClient(REMOTE_ADDR=ip).post(
            '/api/auth/token/', {'email': 'laura@example.com', 'password': WRONG}, format='json'
        )

    assert [log_in('10.0.0.1').status_code, log_in('10.0.0.2').status_code] == [401, 401]
    for n in range(30):
        APIClient(REMOTE_ADDR=f'10.1.0.{n}').get(f'/api/appointments/public/{business.slug}/')

    assert log_in('10.0.0.3').status_code == 429


@pytest.mark.django_db
def test_a_full_cache_only_drops_counts_that_ran_out(settings):
    tiny_database_cache(settings, entries=3)
    for n in range(4):
        cache.set(f'old{n}', [1], 60)
    with connection.cursor() as cursor:
        table = project_settings.CACHES['default']['LOCATION']
        cursor.execute(
            f'UPDATE {table} SET expires = %s',  # noqa: S608 (fixed name from settings)
            [timezone.now() - dt.timedelta(1)],
        )

    for n in range(10):
        cache.set(f'new{n}', [1], 60)

    assert cache_keys() == sorted(f':1:new{n}' for n in range(10))


@pytest.mark.django_db
def test_a_flooded_cache_is_reported_in_the_logs(settings, caplog, monkeypatch):
    """A table far past its usual size means someone is sending requests from many addresses.
    The limits keep working, but the database slows down: whoever runs the app must know."""
    tiny_database_cache(settings, entries=2)
    monkeypatch.setattr(CountersCache, 'last_warning', float('-inf'))

    for n in range(20):
        cache.set(f'visitor{n}', [1], 60)

    warnings = [r for r in caplog.records if r.name == 'core.cache']
    assert len(warnings) == 1  # at most once a minute, not on every request
    assert warnings[0].levelname == 'WARNING'
    assert 'rate-limit' in warnings[0].getMessage()


@pytest.mark.django_db
def test_a_cache_of_normal_size_says_nothing(settings, caplog, monkeypatch):
    tiny_database_cache(settings, entries=2)
    monkeypatch.setattr(CountersCache, 'last_warning', float('-inf'))

    for n in range(8):
        cache.set(f'visitor{n}', [1], 60)

    assert not [r for r in caplog.records if r.name == 'core.cache']
