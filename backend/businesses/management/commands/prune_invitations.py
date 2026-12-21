from django.core.management.base import BaseCommand

from businesses.invitations import prune


class Command(BaseCommand):
    help = 'Delete invitations answered, cancelled or expired more than 30 days ago. Run daily.'

    def handle(self, *args, **options):
        self.stdout.write(f'{prune()} old invitations deleted')
