import pytest
from django.core.cache import cache
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def tasks_run_right_away(settings):
    """Tests run background tasks immediately; emails go to mail.outbox (pytest-django)."""
    settings.TASKS = {'default': {'BACKEND': 'django.tasks.backends.immediate.ImmediateBackend'}}


@pytest.fixture(autouse=True)
def fresh_rate_limits(settings):
    """Rate limits are counted in the cache; each test starts from zero. Tests keep them in
    memory, so tests without the database work too; core/tests/test_throttles.py checks the
    app's real cache, the database."""
    settings.CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
    cache.clear()
