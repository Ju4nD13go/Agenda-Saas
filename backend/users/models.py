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
