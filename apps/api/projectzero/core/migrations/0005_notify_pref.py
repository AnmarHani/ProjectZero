# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("pz_core", "0004_audit"),
    ]
    operations = [
        migrations.CreateModel(
            name="NotifyPref",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("kind", models.CharField(max_length=64)),
                ("in_app", models.BooleanField(default=True)),
                ("email", models.BooleanField(default=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="+", to=settings.AUTH_USER_MODEL
                    ),
                ),
            ],
            options={
                "db_table": "pz_core_notify_pref",
                "constraints": [
                    models.UniqueConstraint(fields=("user", "kind"), name="pz_core_notify_pref_one_per_kind")
                ],
            },
        ),
    ]
