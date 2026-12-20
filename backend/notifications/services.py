import logging
from zoneinfo import ZoneInfo

from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import format_html, format_html_join, strip_tags

from core.formatting import format_time

from .models import Notification

logger = logging.getLogger(__name__)


def send_email(to_email, subject, html_content, appointment, notification_type, text=None):
    """Send one email and record the attempt; never raises, so a mail problem can't break a
    booking. Locally emails print in the console; in production they go through Resend."""
    if not to_email:
        return False

    notification = Notification.objects.create(
        appointment=appointment, type=notification_type, channel='email', status='pending'
    )
    message = EmailMultiAlternatives(
        subject=subject, body=text or strip_tags(html_content), to=[to_email]
    )
    message.attach_alternative(html_content, 'text/html')
    try:
        message.send()
    except Exception as error:
        # Only the error type: SMTP messages can include the recipient's address
        reason = type(error).__name__
        logger.warning(
            'Email %s for appointment %s failed: %s', notification_type, appointment.pk, reason
        )
        notification.status = 'failed'
        notification.error_message = reason
        notification.save()
        return False

    notification.status = 'sent'
    notification.sent_at = timezone.now()
    notification.save()
    return True


def one_line(text):
    return ' '.join(str(text).split())


def appointment_rows(appointment):
    start = appointment.start_datetime.astimezone(ZoneInfo(appointment.business.timezone))
    return [
        ('Cliente', one_line(appointment.client_name)),
        ('Teléfono', one_line(appointment.client_phone)),
        ('Servicio', appointment.service.name),
        ('Profesional', appointment.professional.user.get_full_name()),
        ('Fecha', f'{start:%d/%m/%Y}'),
        ('Hora', format_time(start)),
    ]


def appointment_text(appointment):
    """The same details as plain text, for email apps that don't show HTML."""
    return '\n'.join(f'{label}: {value}' for label, value in appointment_rows(appointment))


def appointment_table(appointment):
    """Appointment details as HTML. format_html escapes every value: visitors write some of them."""
    rows = appointment_rows(appointment)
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
        text=f'Nueva cita agendada en {appointment.business.name}:\n\n'
        f'{appointment_text(appointment)}',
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
        text=f'Recuerda que tienes una cita {when} en {appointment.business.name}:\n\n'
        f'{appointment_text(appointment)}',
    )
