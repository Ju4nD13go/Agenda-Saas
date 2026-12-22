"""Appointment emails carry client names and phones. Until the owner confirms their email,
they are not sent: a mistyped address would hand client data to a stranger (Ley 1581)."""

import datetime as dt

import pytest
from django.utils import timezone

from appointments.models import Appointment
from core.factories import ProfessionalFactory, ServiceFactory
from notifications.reminders import send_due_reminders
from notifications.services import send_confirmation

pytestmark = pytest.mark.django_db


@pytest.fixture
def appointment():
    professional = ProfessionalFactory()
    service = ServiceFactory(business=professional.business)
    start = timezone.now() + dt.timedelta(hours=24, minutes=10)  # inside the reminder window
    return Appointment.objects.create(
        business=professional.business,
        professional=professional,
        service=service,
        client_name='Carlos Ruiz',
        client_phone='3001234567',
        start_datetime=start,
        end_datetime=start + dt.timedelta(minutes=30),
    )


def unconfirm(appointment):
    owner = appointment.business.owner
    owner.email_verified_at = None
    owner.save()


def test_no_client_data_goes_to_an_unconfirmed_email(appointment, mailoutbox):
    unconfirm(appointment)

    assert send_confirmation(appointment) is False
    send_due_reminders(24)

    assert mailoutbox == []


def test_emails_start_once_the_owner_confirms(appointment, mailoutbox):
    unconfirm(appointment)
    send_due_reminders(24)

    owner = appointment.business.owner
    owner.email_verified_at = timezone.now()
    owner.save()
    send_due_reminders(24)

    assert [m.to for m in mailoutbox] == [[owner.email]]
