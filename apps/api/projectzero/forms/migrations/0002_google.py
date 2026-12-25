# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_auto", "0004_connections"), ("pz_forms", "0001_forms")]

    operations = [
        migrations.CreateModel(
            name="GoogleSource",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("google_id", models.CharField(max_length=100)),
                ("keeps_on", models.BooleanField(default=False)),
                ("revision", models.CharField(blank=True, default="", max_length=100)),
                ("taken", models.JSONField(default=dict)),
                ("since", models.CharField(blank=True, default="", max_length=40)),
                ("checked_at", models.DateTimeField(null=True)),
                ("problem", models.CharField(blank=True, default="", max_length=64)),
                (
                    "connection",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="pz_auto.connection",
                    ),
                ),
                (
                    "form",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE, related_name="google", to="pz_forms.form"
                    ),
                ),
            ],
            options={"db_table": "pz_form_google"},
        ),
    ]
