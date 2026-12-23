from django.db.models.signals import pre_save
from django.dispatch import receiver
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken


@receiver(pre_save, sender=OutstandingToken)
def forget_the_token_itself(sender, instance, **kwargs):
    """Closing sessions only needs each token's id (jti). Keeping the whole token would let
    anyone who sees the admin or a database backup log in as that person."""
    instance.token = ''
