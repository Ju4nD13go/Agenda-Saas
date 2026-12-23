"""Links we email to people: one to create a new password, one to confirm the address.

Neither needs a table. The password link uses Django's own generator: it mixes in the
password and the last login, so it stops working once used. The confirmation link is signed
with SECRET_KEY and carries a fingerprint of the email, so it stops working if the email
changes.
"""

import datetime as dt

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.utils.crypto import salted_hmac
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import User

VERIFICATION_LIFETIME = dt.timedelta(days=3)
VERIFICATION_SALT = 'users.confirm-email'


def password_reset_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    # After the #: browsers never send it to a server, so it stays out of hosting logs
    return f'{settings.FRONTEND_URL}/recuperar-clave/nueva#{uid}/{token}'


def user_from_password_link(uid, token):
    """The active account the link belongs to, or None if the link is wrong, used or old.

    Also None while the email is unconfirmed: it may belong to someone else (a typo like
    gmial.com). That stops links sent before those emails stopped getting one."""
    try:
        pk = int(force_str(urlsafe_base64_decode(str(uid))))
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError):
        return None
    user = User.objects.filter(pk=pk, is_active=True, email_verified_at__isnull=False).first()
    if user is None or not default_token_generator.check_token(user, str(token)):
        return None
    return user


def _email_fingerprint(email):
    # Keyed by SECRET_KEY: the link shows nothing that leads back to the address
    return salted_hmac(VERIFICATION_SALT, email.lower()).hexdigest()[:20]


def verification_link(user):
    token = signing.dumps(
        {'u': user.pk, 'e': _email_fingerprint(user.email)}, salt=VERIFICATION_SALT
    )
    return f'{settings.FRONTEND_URL}/confirmar-correo/{token}'


def user_from_verification_link(token):
    """The active account whose current email the link confirms, or None."""
    try:
        data = signing.loads(str(token), salt=VERIFICATION_SALT, max_age=VERIFICATION_LIFETIME)
        pk, fingerprint = int(data['u']), str(data['e'])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None
    user = User.objects.filter(pk=pk, is_active=True).first()
    if user is None or fingerprint != _email_fingerprint(user.email):
        return None
    return user
