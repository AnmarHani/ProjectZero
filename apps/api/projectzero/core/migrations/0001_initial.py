import uuid

from django.db import migrations, models

import projectzero.core.models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="BackupRun",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("kind", models.CharField(choices=[("backup", "Backup"), ("restore_test", "Restore Test")], max_length=16)),
                ("started_at", models.DateTimeField()),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("ok", models.BooleanField(null=True)),
                ("detail", models.TextField(blank=True, default="")),
            ],
            options={"db_table": "pz_core_backup_run"},
        ),
        migrations.CreateModel(
            name="OrgSettings",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "id",
                    models.UUIDField(
                        default=projectzero.core.models.ORG_SETTINGS_ID, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("default_locale", models.CharField(default="en", max_length=8)),
                ("timezone", models.CharField(default="UTC", max_length=64)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("source_url", models.URLField(blank=True, default="")),
            ],
            options={
                "db_table": "pz_core_org_settings",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("id", projectzero.core.models.ORG_SETTINGS_ID)),
                        name="pz_core_org_settings_one_row",
                    )
                ],
            },
        ),
    ]
