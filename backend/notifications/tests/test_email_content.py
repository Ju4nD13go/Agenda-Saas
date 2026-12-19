import datetime as dt
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from appointments.models import Appointment
from core.factories import BusinessFactory, ProfessionalFactory, ScheduleFactory, ServiceFactory
from notifications.services import send_confirmation, send_reminder

pytestmark = pytest.mark.django_db

SENDERS = pytest.mark.parametrize('send', [send_confirmation, send_reminder])


def make_appointment(tz_name='America/Bogota', hour=15, **overrides):
    business = BusinessFactory(timezone=tz_name, name=overrides.pop('business_name', 'Barbería'))
    start = dt.datetime(2027, 1, 12, hour, 0, tzinfo=ZoneInfo(tz_name))
    data = {'client_name': 'Carlos Ruiz', 'client_phone': '3001234567', **overrides}
    appointment = Appointment.objects.create(
        business=business,
        professional=ProfessionalFactory(business=business),
        service=ServiceFactory(business=business),
        start_datetime=start,
        end_datetime=start + dt.timedelta(hours=1),
        **data,
    )
    # Reload: the database returns UTC, which is what the reminder task works with
    return Appointment.objects.get(pk=appointment.pk)


def sent_mail(send, appointment):
    with mock.patch('notifications.services.Mail') as mail:
        assert send(appointment)
    return mail.call_args.kwargs


@SENDERS
@pytest.mark.parametrize('tz_name', ['America/Bogota', 'America/Mexico_City'])
def test_email_shows_the_business_local_time(send, tz_name):
    html = sent_mail(send, make_appointment(tz_name))['html_content']

    assert '3:00 p. m.' in html


@SENDERS
def test_email_shows_the_business_local_date(send):
    """9 p.m. in Bogotá is already the next day in UTC."""
    html = sent_mail(send, make_appointment(hour=21))['html_content']

    assert '12/01/2027' in html
    assert '9:00 p. m.' in html


@SENDERS
def test_visitor_input_is_escaped(send):
    link = '<a href="https://evil.test">Paga aquí</a>'
    html = sent_mail(
        send, make_appointment(client_name=link, client_phone='<b>1</b>', business_name='<i>X</i>')
    )['html_content']

    assert '<a ' not in html
    assert '<b>' not in html
    assert '<i>' not in html
    assert '&lt;a href' in html


@SENDERS
def test_subject_stays_on_one_line(send):
    subject = sent_mail(send, make_appointment(client_name='Carlos\r\nBcc: x@evil.test'))['subject']

    assert '\n' not in subject
    assert '\r' not in subject


def test_names_with_accents_and_apostrophes_stay_readable():
    mail = sent_mail(send_confirmation, make_appointment(client_name="Sofía D'Angelo"))

    assert mail['subject'] == "Nueva cita agendada - Sofía D'Angelo"


@pytest.mark.parametrize(('hour', 'expected'), [(0, '12:00 a. m.'), (12, '12:00 p. m.')])
def test_midnight_and_noon(hour, expected):
    assert expected in sent_mail(send_confirmation, make_appointment(hour=hour))['html_content']


def test_owner_is_notified_even_if_the_name_is_not_text(api_client, no_real_emails):
    """The booking view swallows email errors, so a crash here would go unnoticed."""
    professional = ProfessionalFactory()
    service = ServiceFactory(business=professional.business)
    professional.services.add(service)
    tomorrow = timezone.localdate() + dt.timedelta(days=1)
    ScheduleFactory(professional=professional, day_of_week=tomorrow.weekday())

    response = api_client.post(
        f'/api/appointments/public/{professional.business.slug}/book/',
        {
            'professional_id': professional.pk,
            'service_id': service.pk,
            'start_datetime': f'{tomorrow.isoformat()}T10:00:00',
            'client_name': 123,
            'client_phone': 3001234567,
        },
        format='json',
    )

    assert response.status_code == 201
    assert no_real_emails.return_value.send.call_count == 1
