# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
        ("od_proj", "0001_templates"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="TemplateRun",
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
                ("version_number", models.PositiveIntegerField(null=True)),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("work_item", "Work Item"),
                            ("cycle", "Cycle"),
                            ("project", "Project"),
                        ],
                        max_length=9,
                    ),
                ),
                ("place", models.JSONField(default=dict)),
                ("create_labels", models.BooleanField(default=False)),
                ("schedule_id", models.UUIDField(null=True)),
                ("idempotency_key", models.CharField(max_length=64, null=True)),
                (
                    "state",
                    models.CharField(
                        choices=[
                            ("queued", "Queued"),
                            ("running", "Running"),
                            ("done", "Done"),
                            ("partly", "Partly"),
                            ("failed", "Failed"),
                            ("undone", "Undone"),
                        ],
                        default="queued",
                        max_length=7,
                    ),
                ),
                ("total", models.PositiveIntegerField(default=0)),
                ("done", models.PositiveIntegerField(default=0)),
                ("failed", models.PositiveIntegerField(default=0)),
                ("payload", models.JSONField(null=True)),
                ("started_at", models.DateTimeField(null=True)),
                ("finished_at", models.DateTimeField(null=True)),
                ("undo_until", models.DateTimeField(null=True)),
                ("undone_at", models.DateTimeField(null=True)),
                (
                    "created_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="db.project",
                    ),
                ),
                (
                    "template",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="runs",
                        to="od_proj.template",
                    ),
                ),
                (
                    "version",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="od_proj.templateversion",
                    ),
                ),
            ],
            options={
                "db_table": "od_proj_template_run",
            },
        ),
        migrations.CreateModel(
            name="TemplateInstance",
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
                ("position", models.PositiveIntegerField()),
                ("start_on", models.DateField()),
                ("values", models.JSONField(default=dict)),
                ("project_values", models.JSONField(default=dict)),
                (
                    "state",
                    models.CharField(
                        choices=[
                            ("queued", "Queued"),
                            ("running", "Running"),
                            ("done", "Done"),
                            ("failed", "Failed"),
                            ("undone", "Undone"),
                            ("kept", "Kept"),
                        ],
                        default="queued",
                        max_length=7,
                    ),
                ),
                ("error", models.JSONField(null=True)),
                ("label", models.CharField(blank=True, default="", max_length=255)),
                ("root_kind", models.CharField(blank=True, default="", max_length=9)),
                ("root_id", models.UUIDField(null=True)),
                ("made", models.JSONField(default=dict)),
                ("sealed_epoch", models.BigIntegerField(null=True)),
                (
                    "kept_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "run",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="instances",
                        to="od_proj.templaterun",
                    ),
                ),
            ],
            options={
                "db_table": "od_proj_template_instance",
                "ordering": ["position"],
            },
        ),
        migrations.CreateModel(
            name="MadeFrom",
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
                ("version_number", models.PositiveIntegerField(null=True)),
                ("made_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("top", models.BooleanField(default=False)),
                (
                    "cycle",
                    models.OneToOneField(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="db.cycle",
                    ),
                ),
                (
                    "issue",
                    models.OneToOneField(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="db.issue",
                    ),
                ),
                (
                    "made_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "project",
                    models.OneToOneField(
                        null=True,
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
                        related_name="+",
                        to="od_proj.template",
                    ),
                ),
            ],
            options={
                "db_table": "od_proj_made_from",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(
                                ("cycle", None),
                                ("issue__isnull", False),
                                ("project", None),
                            ),
                            models.Q(
                                ("cycle__isnull", False),
                                ("issue", None),
                                ("project", None),
                            ),
                            models.Q(
                                ("cycle", None),
                                ("issue", None),
                                ("project__isnull", False),
                            ),
                            _connector="OR",
                        ),
                        name="od_proj_made_from_one_thing",
                    )
                ],
            },
        ),
        migrations.AddIndex(
            model_name="templaterun",
            index=models.Index(
                fields=["created_by", "created_at"], name="od_proj_template_run_mine"
            ),
        ),
        migrations.AddConstraint(
            model_name="templaterun",
            constraint=models.UniqueConstraint(
                models.F("created_by"),
                models.F("idempotency_key"),
                name="od_proj_template_run_sent_once",
            ),
        ),
        migrations.AddConstraint(
            model_name="templateinstance",
            constraint=models.UniqueConstraint(
                models.F("run"),
                models.F("position"),
                name="od_proj_template_instance_position_once",
            ),
        ),
    ]
