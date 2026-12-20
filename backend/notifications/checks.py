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
