import datetime as dt
from zoneinfo import ZoneInfo

import pytest
from django.core import mail
from django.utils import timezone

from appointments.models import Appointment
from core.factories import BusinessFactory, ProfessionalFactory, ScheduleFactory, ServiceFactory
from notifications.models import Notification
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
    assert send(appointment)
    message = mail.outbox[-1]
    html, mimetype = message.alternatives[0]
    assert mimetype == 'text/html'
    return {'html_content': html, 'subject': message.subject, 'text': message.body}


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


def test_owner_is_notified_even_if_the_name_is_not_text(
    api_client, mailoutbox, django_capture_on_commit_callbacks
):
    """Email problems never surface to the visitor, so a crash here would go unnoticed."""
    professional = ProfessionalFactory()
    service = ServiceFactory(business=professional.business)
    professional.services.add(service)
    tomorrow = timezone.localdate() + dt.timedelta(days=1)
    ScheduleFactory(professional=professional, day_of_week=tomorrow.weekday())

    with django_capture_on_commit_callbacks(execute=True):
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
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == [professional.business.owner.email]


def test_email_has_a_plain_text_version():
    """Some email apps only show text: the details must be readable there too."""
    text = sent_mail(send_confirmation, make_appointment())['text']
    assert 'Carlos Ruiz' in text
    assert '<' not in text


def test_failed_email_is_recorded_and_does_not_raise(monkeypatch):
    def broken_send(self, *args, **kwargs):
        raise ConnectionError('Resend no responde')

    monkeypatch.setattr('django.core.mail.EmailMultiAlternatives.send', broken_send)
    assert send_confirmation(make_appointment()) is False
    notification = Notification.objects.get()
    assert notification.status == 'failed'
    assert notification.error_message == 'ConnectionError'  # no raw SMTP text: it can hold emails


@SENDERS
def test_plain_text_version_reads_line_by_line(send):
    text = sent_mail(send, make_appointment())['text']
    assert 'Cliente: Carlos Ruiz\n' in text
    assert 'Teléfono: 3001234567\n' in text
    assert 'Hora: 3:00 p. m.' in text
