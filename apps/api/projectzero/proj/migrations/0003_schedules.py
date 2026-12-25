# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
        ("pz_proj", "0002_template_runs"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Schedule",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "template_name_en",
                    models.CharField(blank=True, default="", max_length=255),
                ),
                (
                    "template_name_ar",
                    models.CharField(blank=True, default="", max_length=255),
                ),
                ("repeat", models.JSONField(null=True)),
                ("after_done_days", models.PositiveSmallIntegerField(null=True)),
                ("ahead_days", models.PositiveSmallIntegerField(default=0)),
                ("values", models.JSONField(default=dict)),
                ("next_start_on", models.DateField(null=True)),
                ("next_run_at", models.DateTimeField(null=True)),
                ("last_start_on", models.DateField(null=True)),
                ("last_root_id", models.UUIDField(null=True)),
                (
                    "state",
                    models.CharField(
                        choices=[
                            ("on", "On"),
                            ("paused", "Paused"),
                            ("ended", "Ended"),
                        ],
                        default="on",
                        max_length=6,
                    ),
                ),
                (
                    "pause_reason",
                    models.CharField(blank=True, default="", max_length=32),
                ),
                ("ends_on", models.DateField(null=True)),
                ("failures", models.PositiveSmallIntegerField(default=0)),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="db.project",
                    ),
                ),
                (
                    "template",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="schedules",
                        to="pz_proj.template",
                    ),
                ),
            ],
            options={
                "db_table": "pz_proj_schedule",
                "indexes": [
                    models.Index(
                        fields=["state", "next_run_at"], name="pz_proj_schedule_due"
                    ),
                    models.Index(fields=["project"], name="pz_proj_schedule_project"),
                ],
            },
        ),
    ]
