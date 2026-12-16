from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class EmailUserManager(UserManager):
    def get_by_natural_key(self, email):
        """Log in ignoring case; an exact match wins for accounts older than this rule."""
        try:
            return super().get_by_natural_key(email)
        except self.model.DoesNotExist:
            return self.get(email__iexact=email)


class User(AbstractUser):
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    objects = EmailUserManager()

    def __str__(self):
        return self.email
