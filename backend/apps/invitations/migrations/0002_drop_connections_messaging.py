from django.db import migrations

DROP_OLD_TABLES = """
DROP TABLE IF EXISTS "messages", "conversations", "connections" CASCADE;
DELETE FROM "django_migrations" WHERE "app" IN ('connections', 'messaging');
"""


class Migration(migrations.Migration):

    dependencies = [
        ('invitations', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(DROP_OLD_TABLES, reverse_sql=migrations.RunSQL.noop),
    ]
