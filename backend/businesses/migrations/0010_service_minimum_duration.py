from django.db import migrations, models


def refuse_short_services(apps, schema_editor):
    """Stop instead of changing anyone's prices or durations: an owner has to pick the real one."""
    Service = apps.get_model('businesses', 'Service')
    short = sorted(Service.objects.filter(duration_minutes__lt=5).values_list('pk', flat=True))
    if short:
        raise RuntimeError(
            f'These service ids last less than 5 minutes: {short}. '
            'Give each one its real duration in the admin, then run migrate again.'
        )


class Migration(migrations.Migration):
    dependencies = [('businesses', '0009_invitation_name_optional_email')]

    operations = [
        migrations.RunPython(refuse_short_services, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='service',
            constraint=models.CheckConstraint(
                condition=models.Q(duration_minutes__gte=5),
                name='service_lasts_at_least_5_minutes',
            ),
        ),
    ]
