from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):
    """The table behind settings.CACHES, where rate limits are counted. Part of migrate so no
    server can start without it; createcachetable skips a table that already exists."""
    call_command('createcachetable', database=schema_editor.connection.alias, verbosity=0)


class Migration(migrations.Migration):
    dependencies = [('users', '0004_email_verified_at')]

    operations = [migrations.RunPython(create_cache_table, migrations.RunPython.noop)]
