"""Queue the account emails. Call these once the account is saved: the worker looks it up."""

import logging

from notifications.tasks import send_password_reset_email, send_verification_email

logger = logging.getLogger(__name__)


def _queue(task, user):
    try:
        task.enqueue(user.pk)
    except Exception:
        # The person can ask again ("Enviar de nuevo"); a queue problem must not break sign-up
        logger.exception('Could not queue %s for user %s', task.name, user.pk)


def queue_password_reset(user):
    _queue(send_password_reset_email, user)


def queue_verification(user):
    _queue(send_verification_email, user)
