from django.db import migrations, models


def refuse_empty_appointments(apps, schema_editor):
    """Stop instead of guessing a duration: a longer appointment could overlap another one."""
    Appointment = apps.get_model('appointments', 'Appointment')
    empty = sorted(
        Appointment.objects.filter(end_datetime__lte=models.F('start_datetime')).values_list(
            'pk', flat=True
        )
    )
    if empty:
        raise RuntimeError(
            f'These appointment ids end when or before they start: {empty}. '
            'Fix their end time in the admin, then run migrate again.'
        )


class Migration(migrations.Migration):
    dependencies = [('appointments', '0004_no_overlapping_appointments')]

    operations = [
        migrations.RunPython(refuse_empty_appointments, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='appointment',
            constraint=models.CheckConstraint(
                condition=models.Q(end_datetime__gt=models.F('start_datetime')),
                name='appointment_ends_after_it_starts',
            ),
        ),
    ]
