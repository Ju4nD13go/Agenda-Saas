from unittest import mock

import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def no_real_emails():
    """Tests must never hit SendGrid, even if a real API key is in the local .env."""
    with mock.patch('notifications.services.SendGridAPIClient') as client:
        yield client
