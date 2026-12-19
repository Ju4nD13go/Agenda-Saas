from django.db import migrations, models


def copy_from_service(apps, schema_editor):
    """Existing appointments take today's price and their real length (the best data we have)."""
    Appointment = apps.get_model('appointments', 'Appointment')
    for appointment in Appointment.objects.select_related('service'):
        appointment.price = appointment.service.price
        length = appointment.end_datetime - appointment.start_datetime
        appointment.duration_minutes = max(0, int(length.total_seconds() // 60))
        appointment.save(update_fields=['price', 'duration_minutes'])


class Migration(migrations.Migration):
    dependencies = [
        ('appointments', '0002_remove_appointment_client_email_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='appointment',
            name='price',
            field=models.DecimalField(decimal_places=2, max_digits=10, null=True),
        ),
        migrations.AddField(
            model_name='appointment',
            name='duration_minutes',
            field=models.PositiveIntegerField(null=True),
        ),
        migrations.RunPython(copy_from_service, migrations.RunPython.noop),
    ]
