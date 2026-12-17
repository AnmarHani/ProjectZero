# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.contrib.postgres.fields
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("od_org", "0006_invitations")]
    operations = [
        migrations.CreateModel(
            name="Provider",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "provider",
                    models.CharField(
                        choices=[("google", "Google"), ("password", "Password")], max_length=32, unique=True
                    ),
                ),
                ("enabled", models.BooleanField(default=False)),
                (
                    "allowed_domains",
                    django.contrib.postgres.fields.ArrayField(
                        base_field=models.CharField(max_length=253), default=list, size=None
                    ),
                ),
                ("settings", models.JSONField(default=dict)),
                ("last_test_at", models.DateTimeField(null=True)),
                ("last_test_ok", models.BooleanField(null=True)),
                ("last_test_problem", models.CharField(blank=True, default="", max_length=32)),
                ("tested_hash", models.CharField(blank=True, default="", max_length=64)),
            ],
            options={"db_table": "od_org_provider"},
        ),
    ]
