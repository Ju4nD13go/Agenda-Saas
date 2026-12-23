"""Work that runs in the background, outside the request.

Tasks are stored in PostgreSQL and run by `manage.py db_worker` (Django 6 tasks + the
django-tasks-db backend), so there is no Redis or Celery to operate.
"""

from django.tasks import task

from appointments.models import Appointment
from users import tokens
from users.models import User

from .services import (
    send_confirmation,
    send_email_verification,
    send_password_help,
    send_password_reset,
)


@task
def send_booking_confirmation(appointment_id):
    appointment = (
        Appointment.objects.select_related('business__owner', 'service', 'professional__user')
        .filter(pk=appointment_id)
        .first()
    )
    if appointment is None:  # deleted after it was queued: nothing to tell
        return
    if appointment.notifications.filter(type='confirmation', status='sent').exists():
        return  # already sent (the task ran twice)
    send_confirmation(appointment)


# Account emails get only the account id: the link is made here, in the worker, so it is
# never stored in the task table.


class EmailNotSent(Exception):
    """Marks the task as failed, so a lost account email shows up in the admin. The message
    never includes the link."""


@task
def send_password_reset_email(user_id):
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        return
    # Decided when it goes out. An unconfirmed email may belong to someone else, so it never
    # gets a link that opens the account: only a way to ask a person for help.
    if user.email_verified_at is None:
        sent = send_password_help(user)
    else:
        sent = send_password_reset(user, tokens.password_reset_link(user))
    if not sent:
        raise EmailNotSent(f'Password reset email for user {user_id} was not sent')


@task
def send_verification_email(user_id):
    user = User.objects.filter(pk=user_id, is_active=True, email_verified_at=None).first()
    if user is not None and not send_email_verification(user, tokens.verification_link(user)):
        raise EmailNotSent(f'Verification email for user {user_id} was not sent')
