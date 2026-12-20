"""Inviting professionals: create, resend, cancel and accept invitations.

The link carries a random token; only its sha256 hash is stored, so the database alone can't
be used to join a team. A link works once and for seven days. Inviting the same email again,
or resending, makes the previous link stop working.
"""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from notifications.services import send_invitation

from .models import Invitation, Membership, Professional

LIFETIME = timedelta(days=7)
NOT_VALID = 'Esta invitación ya no sirve. Pídele a {name} que te envíe otra.'
UNKNOWN = 'Esta invitación ya no sirve. Pídele al dueño del negocio que te envíe otra.'
ELSEWHERE = (
    'Ya trabajas en otro negocio en Agenda. Por ahora cada persona puede estar en un solo '
    'negocio: pídele a ese negocio que te quite de su equipo y vuelve a abrir este enlace.'
)


class InvitationError(Exception):
    pass


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def link_for(token):
    return f'{settings.FRONTEND_URL}/invitacion/{token}'


def _fresh_link(invitation):
    """A new token and seven more days; the old link stops working once saved."""
    token = secrets.token_urlsafe(32)
    invitation.token_hash = hash_token(token)
    invitation.expires_at = timezone.now() + LIFETIME
    return link_for(token)


def _email_once_saved(invitation, link):
    pk = invitation.pk
    transaction.on_commit(
        lambda: send_invitation(
            Invitation.objects.select_related('business', 'invited_by').get(pk=pk), link
        )
    )


def open_invitations(business):
    return business.invitations.filter(
        accepted_at__isnull=True, cancelled_at__isnull=True, expires_at__gt=timezone.now()
    )


def invite(business, invited_by, email, services):
    """Returns (invitation, link). An open invitation to the same email is replaced."""
    with transaction.atomic():
        business.invitations.filter(
            email=email, accepted_at__isnull=True, cancelled_at__isnull=True
        ).update(cancelled_at=timezone.now())
        invitation = Invitation(business=business, email=email, invited_by=invited_by)
        link = _fresh_link(invitation)
        invitation.save()
        invitation.services.set(services)
        _email_once_saved(invitation, link)
    return invitation, link


def resend(invitation):
    with transaction.atomic():
        link = _fresh_link(invitation)
        invitation.save(update_fields=['token_hash', 'expires_at'])
        _email_once_saved(invitation, link)
    return link


def cancel(invitation):
    invitation.cancelled_at = timezone.now()
    invitation.save(update_fields=['cancelled_at'])


def find(token, lock=False):
    """The usable invitation for this token, or None (unknown, used, cancelled or expired)."""
    invitations = Invitation.objects.select_related('business', 'invited_by')
    if lock:
        invitations = invitations.select_for_update(of=('self',))
    invitation = invitations.filter(token_hash=hash_token(str(token))).first()
    if invitation is None or invitation.accepted_at or invitation.cancelled_at:
        return None
    if invitation.expires_at <= timezone.now():
        return None
    return invitation


def not_valid_message(token):
    invitation = (
        Invitation.objects.select_related('invited_by')
        .filter(token_hash=hash_token(str(token)))
        .first()
    )
    if invitation is None:
        return UNKNOWN
    return NOT_VALID.format(name=invitation.invited_by.first_name or 'el dueño del negocio')


def accept(token, user):
    """Join the team. Runs in the caller's transaction; raises InvitationError if not allowed,
    and returns None if the link is no longer usable (another tab already used it)."""
    invitation = find(token, lock=True)
    if invitation is None:
        return None
    business = invitation.business

    professional = Professional.objects.filter(user=user).first()
    membership = Membership.objects.filter(user=user).first()
    if professional is not None and professional.business_id != business.pk:
        raise InvitationError(ELSEWHERE)
    if membership is not None and membership.business_id != business.pk:
        raise InvitationError(ELSEWHERE)

    services = invitation.services.filter(business=business, is_active=True)
    if professional is None:
        professional = Professional.objects.create(business=business, user=user)
    else:
        professional.is_active = True
        professional.save(update_fields=['is_active'])
    professional.services.set(services)
    if membership is None:
        Membership.objects.create(user=user, business=business, role=Membership.STAFF)

    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=['accepted_at'])
    return professional
