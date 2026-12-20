from django.core.management.base import BaseCommand

from notifications.reminders import send_due_reminders


class Command(BaseCommand):
    help = 'Send the 24-hour and 1-hour appointment reminders. Run it every 15 minutes (cron).'

    def handle(self, *args, **options):
        for hours in (24, 1):
            sent = send_due_reminders(hours)
            self.stdout.write(f'{sent} recordatorios de {hours} h enviados')
