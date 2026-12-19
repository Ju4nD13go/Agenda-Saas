from django.db import migrations
from django.db.models import F


def remove_cross_business_links(apps, schema_editor):
    """Before the fix, a professional could be given services of another business."""
    Through = apps.get_model('businesses', 'Professional').services.through
    Through.objects.exclude(service__business_id=F('professional__business_id')).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('businesses', '0004_validate_business_timezone'),
    ]

    operations = [
        migrations.RunPython(remove_cross_business_links, migrations.RunPython.noop),
    ]
