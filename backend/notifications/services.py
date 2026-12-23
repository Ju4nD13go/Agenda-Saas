import logging
from urllib.parse import quote
from zoneinfo import ZoneInfo

from django.conf import settings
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


def one_line(text, limit=None):
    text = ' '.join(str(text).split())
    if limit and len(text) > limit:
        return text[: limit - 1].rstrip() + '…'
    return text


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


def owner_email(appointment):
    """Where the owner's appointment emails go, or None until the owner confirms the address.
    These emails carry client names and phones: a mistyped address would hand them to a
    stranger (Ley 1581). The panel asks the owner to confirm it."""
    owner = appointment.business.owner
    return owner.email if owner.email_verified_at else None


def send_confirmation(appointment):
    html_content = format_html(
        '<h2>Nueva cita agendada</h2>'
        '<p>Se ha agendado una nueva cita en <strong>{}</strong>:</p>{}',
        appointment.business.name,
        appointment_table(appointment),
    )
    return send_email(
        to_email=owner_email(appointment),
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
        to_email=owner_email(appointment),
        subject=f'Recordatorio - Cita de {one_line(appointment.client_name)} {when}',
        html_content=html_content,
        appointment=appointment,
        notification_type='reminder_24h' if hours_before == 24 else 'reminder_1h',
        text=f'Recuerda que tienes una cita {when} en {appointment.business.name}:\n\n'
        f'{appointment_text(appointment)}',
    )


def send_invitation(invitation, link):
    """The invitation email. The link is the key to join the team: it is never logged, and a
    failure only logs, because the owner can still share the link by WhatsApp. Names are cut
    short: an owner types them, and the email goes out from our domain."""
    business = one_line(invitation.business.name, 60)
    inviter = one_line(invitation.invited_by.first_name, 30) or business
    html_content = format_html(
        '<h2>{} te invitó a unirte a {}</h2>'
        '<p>Únete al equipo de <strong>{}</strong> en Agenda. Ahí podrás ver tus citas del día '
        'desde el celular.</p>'
        '<p><a href="{}" style="display:inline-block;background:#15803d;color:#ffffff;'
        'padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:bold">'
        'Aceptar la invitación</a></p>'
        '<p>Si el botón no abre, copia este enlace en tu navegador:<br>{}</p>'
        '<p>El enlace sirve durante 7 días. Si tienes dudas, escríbele a {}. Si no esperabas '
        'este correo, ignóralo.</p>',
        inviter,
        business,
        business,
        link,
        link,
        inviter,
    )
    text = (
        f'{inviter} te invitó a unirte al equipo de {business} en Agenda. Ahí podrás ver tus '
        'citas del día desde el celular.\n\n'
        f'Acepta la invitación aquí: {link}\n\n'
        f'El enlace sirve durante 7 días. Si tienes dudas, escríbele a {inviter}. '
        'Si no esperabas este correo, ignóralo.'
    )
    message = EmailMultiAlternatives(
        subject=f'{inviter} te invitó a unirte a {business}', body=text, to=[invitation.email]
    )
    message.attach_alternative(html_content, 'text/html')
    try:
        message.send()
    except Exception as error:
        logger.warning('Invitation %s email failed: %s', invitation.pk, type(error).__name__)
        return False
    return True


def send_link_email(to, subject, lines, button, link, closing, kind):
    """An email whose point is one link (account emails). The link is a key: it is never
    logged, and a failure logs only the error type. Never raises. With no link, only text."""
    paragraphs = format_html_join('', '<p>{}</p>', ((line,) for line in lines))
    if link is None:
        html_content = format_html('{}<p>{}</p>', paragraphs, closing)
        text = '\n\n'.join([*lines, closing])
    else:
        html_content = format_html(
            '{}<p><a href="{}" style="display:inline-block;background:#15803d;color:#ffffff;'
            'padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:bold">{}</a>'
            '</p><p>Si el botón no abre, copia este enlace en tu navegador:<br>{}</p><p>{}</p>',
            paragraphs,
            link,
            button,
            link,
            closing,
        )
        text = '\n\n'.join([*lines, f'{button}: {link}', closing])
    message = EmailMultiAlternatives(subject=subject, body=text, to=[to])
    message.attach_alternative(html_content, 'text/html')
    try:
        message.send()
    except Exception as error:
        # error, not warning: without this email the person cannot get into their account
        logger.error('%s email failed: %s', kind, type(error).__name__)
        return False
    return True


def send_password_reset(user, link):
    name = one_line(user.first_name, 30)
    return send_link_email(
        to=user.email,
        subject='Crea tu contraseña nueva de Agenda',
        lines=[
            f'Hola{" " + name if name else ""}:',
            'Alguien pidió una contraseña nueva para tu cuenta de Agenda. Si fuiste tú, usa '
            'este botón. El enlace sirve durante 1 hora y una sola vez.',
        ],
        button='Crear contraseña nueva',
        link=link,
        closing='Si no la pediste, ignora este correo: tu contraseña actual sigue igual.',
        kind='Password reset',
    )


def support_link(message):
    """A wa.me link to support with the message already written, or None in development
    (a deploy without SUPPORT_WHATSAPP fails its checks, E003)."""
    number = settings.SUPPORT_WHATSAPP
    return f'https://wa.me/{number}?text={quote(message, safe="")}' if number else None


def send_password_help(user):
    """Instead of a new-password link, for an email that was never confirmed: it may belong to
    someone else (a typo like gmial.com), so it must not open the account. A person helps
    instead, and checks first that the account is theirs."""
    name = one_line(user.first_name, 30)
    lines = [
        f'Hola{" " + name if name else ""}:',
        'Alguien pidió una contraseña nueva para tu cuenta de Agenda. Tu correo todavía no está '
        'confirmado, así que, para cuidar tu cuenta, no podemos enviarte el enlace por correo.',
    ]
    link = support_link(
        f'Hola, necesito ayuda para entrar a mi cuenta de Agenda. Mi correo es {user.email}.'
    )
    lines.append(
        'Escríbenos por WhatsApp y te ayudamos a entrar. Antes, comprobaremos que la cuenta es '
        'tuya.'
        if link
        else 'Pídele ayuda al equipo de Agenda para entrar.'
    )
    return send_link_email(
        to=user.email,
        subject='Te ayudamos a entrar a Agenda',
        lines=lines,
        button='Escribirnos por WhatsApp',
        link=link,
        closing='Si no la pediste, ignora este correo: tu contraseña actual sigue igual.',
        kind='Password help',
    )


def send_email_changed_notice(old_email, first_name):
    """To the old address after the account's email changed. If it wasn't them, someone with
    the password moved the account, and this is how they find out. The new address is never
    shown: it may be the stranger's."""
    name = one_line(first_name, 30)
    link = support_link(
        f'Hola, alguien cambió el correo de mi cuenta de Agenda. Mi correo era {old_email}.'
    )
    return send_link_email(
        to=old_email,
        subject='El correo de tu cuenta de Agenda cambió',
        lines=[
            f'Hola{" " + name if name else ""}:',
            'El correo de tu cuenta de Agenda se cambió por otro. Si fuiste tú, no tienes que '
            'hacer nada.',
            'Si no fuiste tú, escríbenos por WhatsApp y te ayudamos a recuperar tu cuenta.'
            if link
            else 'Si no fuiste tú, pídele ayuda al equipo de Agenda.',
        ],
        button='Escribirnos por WhatsApp',
        link=link,
        closing='Por seguridad, este aviso no muestra el correo nuevo.',
        kind='Email changed notice',
    )


def send_email_verification(user, link):
    name = one_line(user.first_name, 30)
    return send_link_email(
        to=user.email,
        subject='Confirma tu correo en Agenda',
        lines=[
            f'Hola{" " + name if name else ""}:',
            'Confirma que este es tu correo. Así te llegan los avisos de tus citas y puedes '
            'recuperar tu contraseña si la olvidas.',
            'Si al abrirlo te pide entrar, usa tu contraseña: es para cuidar tu cuenta.',
        ],
        button='Confirmar mi correo',
        link=link,
        closing='El enlace sirve durante 3 días. Si no creaste una cuenta en Agenda, ignora '
        'este correo.',
        kind='Email verification',
    )
