import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def tasks_run_right_away(settings):
    """Tests run background tasks immediately; emails go to mail.outbox (pytest-django)."""
    settings.TASKS = {'default': {'BACKEND': 'django.tasks.backends.immediate.ImmediateBackend'}}
