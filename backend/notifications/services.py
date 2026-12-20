import logging
from zoneinfo import ZoneInfo

from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import format_html, format_html_join, strip_tags

from core.formatting import format_time

from .models import Notification

logger = logging.getLogger(__name__)


def send_email(to_email, subject, html_content, appointment, notification_type):
    """Send one email and record the attempt; never raises, so a mail problem can't break a
    booking. Locally emails print in the console; in production they go through Resend."""
    if not to_email:
        return False

    notification = Notification.objects.create(
        appointment=appointment, type=notification_type, channel='email', status='pending'
    )
    message = EmailMultiAlternatives(subject=subject, body=strip_tags(html_content), to=[to_email])
    message.attach_alternative(html_content, 'text/html')
    try:
        message.send()
    except Exception as error:
        logger.exception('Email %s for appointment %s failed', notification_type, appointment.pk)
        notification.status = 'failed'
        notification.error_message = str(error)
        notification.save()
        return False

    notification.status = 'sent'
    notification.sent_at = timezone.now()
    notification.save()
    return True


def one_line(text):
    return ' '.join(str(text).split())


def appointment_table(appointment):
    """Appointment details as HTML. format_html escapes every value: visitors write some of them."""
    start = appointment.start_datetime.astimezone(ZoneInfo(appointment.business.timezone))
    time = format_time(start)
    rows = [
        ('Cliente', appointment.client_name),
        ('Teléfono', appointment.client_phone),
        ('Servicio', appointment.service.name),
        ('Profesional', appointment.professional.user.get_full_name()),
        ('Fecha', f'{start:%d/%m/%Y}'),
        ('Hora', time),
    ]
    return format_html(
        '<table>{}</table>',
        format_html_join('', '<tr><td><strong>{}:</strong></td><td>{}</td></tr>', rows),
    )


def send_confirmation(appointment):
    html_content = format_html(
        '<h2>Nueva cita agendada</h2>'
        '<p>Se ha agendado una nueva cita en <strong>{}</strong>:</p>{}',
        appointment.business.name,
        appointment_table(appointment),
    )
    return send_email(
        to_email=appointment.business.owner.email,
        subject=f'Nueva cita agendada - {one_line(appointment.client_name)}',
        html_content=html_content,
        appointment=appointment,
        notification_type='confirmation',
    )


def send_reminder(appointment, hours_before=24):
    when = 'mañana' if hours_before == 24 else 'en 1 hora'
    html_content = format_html(
        '<h2>Recordatorio de cita</h2>'
        '<p>Recuerda que tienes una cita {} en <strong>{}</strong>:</p>{}',
        when,
        appointment.business.name,
        appointment_table(appointment),
    )
    return send_email(
        to_email=appointment.business.owner.email,
        subject=f'Recordatorio - Cita de {one_line(appointment.client_name)} {when}',
        html_content=html_content,
        appointment=appointment,
        notification_type='reminder_24h' if hours_before == 24 else 'reminder_1h',
    )
