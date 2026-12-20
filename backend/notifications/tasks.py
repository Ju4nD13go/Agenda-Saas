"""Work that runs in the background, outside the request.

Tasks are stored in PostgreSQL and run by `manage.py db_worker` (Django 6 tasks + the
django-tasks-db backend), so there is no Redis or Celery to operate.
"""

from django.tasks import task

from appointments.models import Appointment

from .services import send_confirmation


@task
def send_booking_confirmation(appointment_id):
    appointment = Appointment.objects.select_related(
        'business__owner', 'service', 'professional__user'
    ).get(pk=appointment_id)
    send_confirmation(appointment)
