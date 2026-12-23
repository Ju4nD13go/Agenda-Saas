from django.conf import settings
from django.core.checks import Error, Tags, register


@register(Tags.security, deploy=True)
def email_really_goes_out(app_configs, **kwargs):
    """Without a Resend key, emails (with client names and phones) only print in the logs."""
    if settings.RESEND_API_KEY:
        return []
    return [
        Error(
            'RESEND_API_KEY is empty: emails would be printed in the logs instead of sent.',
            hint='Set RESEND_API_KEY and DEFAULT_FROM_EMAIL before going live.',
            id='notifications.E001',
        )
    ]


@register(Tags.security, deploy=True)
def links_use_https(app_configs, **kwargs):
    """Emailed links open a session (new password): they must never travel in the clear."""
    if settings.FRONTEND_URL.startswith('https://'):
        return []
    return [
        Error(
            'FRONTEND_URL does not start with https://: emailed links would travel unencrypted.',
            hint='Set FRONTEND_URL to the https:// address of the web app.',
            id='notifications.E002',
        )
    ]
