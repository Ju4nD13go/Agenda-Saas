"""Lets someone try to log in again after too many wrong passwords on their email.

Support uses it after checking who the person is (docs/soporte.md): an unconfirmed email
gets no new-password link, so this is its only way out before the hour ends."""

from django.core.management.base import BaseCommand

from users.models import User
from users.session import LoginEmailThrottle


class Command(BaseCommand):
    help = 'Borra los intentos fallidos de inicio de sesión de un correo.'

    def add_arguments(self, parser):
        parser.add_argument('email')

    def handle(self, *args, email, **options):
        email = email.strip()
        throttle = LoginEmailThrottle()
        throttle.cache.delete(throttle.key_for(email))
        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write(f'Listo: {email.lower()} ya puede volver a intentar entrar.')
        else:
            self.stdout.write(f'No hay ninguna cuenta con {email}. Revisa cómo está escrito.')
