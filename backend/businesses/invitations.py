"""Inviting professionals: create, resend, cancel and accept invitations.

The link carries a random token; only its sha256 hash is stored, so the database alone can't
be used to join a team. A link works once and for seven days. Inviting the same email again,
or resending, makes the previous link stop working.

An invitation without an email is an open link the owner shares on WhatsApp: whoever opens
it first joins, with their own account or one they create there.
"""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from notifications.services import send_invitation

from .models import Business, Invitation, Membership, Professional

LIFETIME = timedelta(days=7)
NOT_VALID = 'Esta invitación ya no sirve. Pídele a {name} que te envíe otra.'
UNKNOWN = 'Esta invitación ya no sirve. Pídele al dueño del negocio que te envíe otra.'
ELSEWHERE = (
    'Ya trabajas en otro negocio en Agenda. Por ahora cada persona puede estar en un solo '
    'negocio: pídele a ese negocio que te quite de su equipo y vuelve a abrir este enlace.'
)
ALREADY_HERE = (
    'Ya estás en el equipo de {business}. Este enlace es para la persona que invitaste: '
    'compártelo con ella.'
)
WAS_REMOVED = (
    'Ya estuviste en el equipo de {business}. Para volver, pídele a {name} que te invite con '
    'tu correo.'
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
    if not invitation.email:
        return  # shared on WhatsApp: there is no one to email
    pk = invitation.pk
    # robust: a mail problem after saving must not turn the owner's answer into an error,
    # they still get the link to share by WhatsApp
    transaction.on_commit(
        lambda: send_invitation(
            Invitation.objects.select_related('business', 'invited_by').get(pk=pk), link
        ),
        robust=True,
    )


def waiting_invitations(business):
    """Sent and not answered: still open or already expired (the owner can send them again)."""
    return business.invitations.filter(accepted_at__isnull=True, cancelled_at__isnull=True)


def invite(business, invited_by, name, email, services):
    """Returns (invitation, link). An open invitation to the same email is replaced; without
    an email nothing is replaced (two people may share a name)."""
    with transaction.atomic():
        if email:
            # Two invitations to the same email at once wait in line instead of failing
            Business.objects.select_for_update().filter(pk=business.pk).first()
            business.invitations.filter(
                email=email, accepted_at__isnull=True, cancelled_at__isnull=True
            ).update(cancelled_at=timezone.now())
        invitation = Invitation(business=business, name=name, email=email, invited_by=invited_by)
        link = _fresh_link(invitation)
        invitation.save()
        invitation.services.set(services)
        _email_once_saved(invitation, link)
    return invitation, link


def _locked_waiting(business, pk):
    return waiting_invitations(business).select_for_update().filter(pk=pk).first()


def resend(business, pk):
    """New link and seven more days, also for an expired one. None if it was answered."""
    with transaction.atomic():
        invitation = _locked_waiting(business, pk)
        if invitation is None:
            return None, None
        link = _fresh_link(invitation)
        invitation.save(update_fields=['token_hash', 'expires_at'])
        _email_once_saved(invitation, link)
    return invitation, link


def cancel(business, pk):
    with transaction.atomic():
        invitation = _locked_waiting(business, pk)
        if invitation is None:
            return False
        invitation.cancelled_at = timezone.now()
        invitation.save(update_fields=['cancelled_at'])
    return True


def prune(older_than=timedelta(days=30)):
    """Forget invitations (and the email they hold) a month after they stopped mattering."""
    limit = timezone.now() - older_than
    finished = Invitation.objects.filter(
        models.Q(accepted_at__lt=limit)
        | models.Q(cancelled_at__lt=limit)
        | models.Q(accepted_at__isnull=True, expires_at__lt=limit)
    )
    return finished.delete()[0]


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
    if not invitation.email:
        # An open link is for someone new: the owner trying it on their phone, or a teammate
        # who got it forwarded, must not use it up
        is_owner = membership is not None and membership.role == Membership.OWNER
        if is_owner or (professional is not None and professional.is_active):
            raise InvitationError(ALREADY_HERE.format(business=business.name))
        if professional is not None:
            # Someone the owner removed: coming back (with their clients' history) is the
            # owner's call, by an invitation to their email, not a link seen in a group chat
            inviter = invitation.invited_by.first_name or 'el dueño del negocio'
            raise InvitationError(WAS_REMOVED.format(business=business.name, name=inviter))

    services = invitation.services.filter(business=business, is_active=True)
    if professional is None:
        professional = Professional.objects.create(business=business, user=user)
        professional.services.set(services)
    else:
        professional.is_active = True
        professional.save(update_fields=['is_active'])
        if services:  # coming back: keep the services they had unless the invitation says
            professional.services.set(services)
    if membership is None:
        Membership.objects.create(user=user, business=business, role=Membership.STAFF)

    invitation.accepted_at = timezone.now()
    # The person has an account now: who the link was for is no longer needed
    invitation.name = ''
    invitation.email = ''
    invitation.save(update_fields=['accepted_at', 'name', 'email'])
    return professional
