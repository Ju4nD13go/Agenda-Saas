from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models.functions import Lower


class EmailUserManager(UserManager):
    def get_by_natural_key(self, email):
        """Find an account by email ignoring case: phone keyboards capitalize the first letter."""
        return self.get(email__iexact=email)


class User(AbstractUser):
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    # When the person opened the link we emailed them: proof the address is theirs
    email_verified_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    objects = EmailUserManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower('email'),
                name='unique_email_ignoring_case',
                violation_error_message='Ya hay una cuenta con este correo.',
            )
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        """A new email starts unconfirmed, wherever it changed (the admin, the app): otherwise
        it inherits the proof of the old one and can ask for a new-password link. Changing
        only capital letters keeps it, since it is the same inbox."""
        update_fields = kwargs.get('update_fields')
        if (
            self.pk
            and self.email_verified_at is not None
            and (update_fields is None or 'email' in update_fields)
        ):
            saved = User.objects.filter(pk=self.pk).values_list('email', flat=True).first()
            if saved is not None and saved.lower() != self.email.lower():
                self.email_verified_at = None
                if update_fields is not None:
                    kwargs['update_fields'] = {*update_fields, 'email_verified_at'}
        super().save(*args, **kwargs)
