import django.contrib.postgres.constraints
import django.contrib.postgres.fields.ranges
from django.db import migrations, models

import appointments.models

OVERLAPS = """
    SELECT a.id, b.id
    FROM appointments_appointment a
    JOIN appointments_appointment b
      ON a.professional_id = b.professional_id
     AND a.id < b.id
     AND a.start_datetime < b.end_datetime
     AND b.start_datetime < a.end_datetime
    WHERE a.status IN ('pending', 'confirmed') AND b.status IN ('pending', 'confirmed')
"""


def stop_if_appointments_overlap(apps, schema_editor):
    """The constraint can't be created over overlapping data; say which rows, change nothing."""
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(OVERLAPS)
        pairs = cursor.fetchall()
    if pairs:
        listed = ', '.join(f'{a} y {b}' for a, b in pairs[:20])
        raise RuntimeError(
            f'Hay {len(pairs)} pares de citas activas cruzadas (ids {listed}). '
            'Cancela o mueve una de cada par y vuelve a migrar.'
        )


class Migration(migrations.Migration):
    dependencies = [
        ('appointments', '0003_appointment_snapshots'),
    ]

    operations = [
        migrations.AlterField(
            model_name='appointment',
            name='price',
            field=models.DecimalField(decimal_places=2, max_digits=10),
        ),
        migrations.AlterField(
            model_name='appointment',
            name='duration_minutes',
            field=models.PositiveIntegerField(),
        ),
        # Lets a GiST index compare the professional with '=' next to the time range.
        # Not dropped when going back: other objects may use it.
        migrations.RunSQL('CREATE EXTENSION IF NOT EXISTS btree_gist', migrations.RunSQL.noop),
        migrations.RunPython(stop_if_appointments_overlap, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='appointment',
            constraint=django.contrib.postgres.constraints.ExclusionConstraint(
                condition=models.Q(('status__in', ('pending', 'confirmed'))),
                expressions=[
                    (
                        appointments.models.TstzRange(
                            'start_datetime',
                            'end_datetime',
                            django.contrib.postgres.fields.ranges.RangeBoundary(),
                        ),
                        '&&',
                    ),
                    ('professional', '='),
                ],
                name='no_overlapping_active_appointments',
            ),
        ),
    ]
