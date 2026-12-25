# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
        ("pz_org", "0010_teams"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Template",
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
                ("name_en", models.CharField(blank=True, default="", max_length=255)),
                ("name_ar", models.CharField(blank=True, default="", max_length=255)),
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
                ("description_en", models.TextField(blank=True, default="")),
                ("description_ar", models.TextField(blank=True, default="")),
                ("logo_props", models.JSONField(default=dict)),
                ("draft", models.JSONField(null=True)),
                ("draft_rev", models.PositiveIntegerField(default=0)),
                (
                    "source_kind",
                    models.CharField(
                        choices=[
                            ("work_item", "Work Item"),
                            ("cycle", "Cycle"),
                            ("project", "Project"),
                        ],
                        max_length=9,
                        null=True,
                    ),
                ),
                ("source_project_id", models.UUIDField(null=True)),
                ("told_managers_at", models.DateTimeField(null=True)),
                (
                    "example_key",
                    models.CharField(max_length=64, null=True, unique=True),
                ),
                ("hidden_at", models.DateTimeField(null=True)),
                ("for_schedule", models.BooleanField(default=False)),
                ("uses", models.PositiveIntegerField(default=0)),
                ("last_used_at", models.DateTimeField(null=True)),
                (
                    "audience",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="pz_org.audience",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "pz_proj_template",
            },
        ),
        migrations.CreateModel(
            name="TemplateVersion",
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
                ("number", models.PositiveIntegerField()),
                ("format", models.PositiveSmallIntegerField()),
                ("payload", models.JSONField()),
                ("counts", models.JSONField(default=dict)),
                (
                    "published_at",
                    models.DateTimeField(default=django.utils.timezone.now),
                ),
                (
                    "published_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "template",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="versions",
                        to="pz_proj.template",
                    ),
                ),
            ],
            options={
                "db_table": "pz_proj_template_version",
            },
        ),
        migrations.AddField(
            model_name="template",
            name="current_version",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="pz_proj.templateversion",
            ),
        ),
        migrations.CreateModel(
            name="TemplatePlace",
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
                    "place_type",
                    models.CharField(
                        choices=[
                            ("organization", "Organization"),
                            ("department", "Department"),
                            ("folder", "Folder"),
                            ("project", "Project"),
                        ],
                        max_length=12,
                    ),
                ),
                (
                    "department",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="pz_org.department",
                    ),
                ),
                (
                    "folder",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="pz_org.folder",
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="db.project",
                    ),
                ),
                (
                    "template",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="places",
                        to="pz_proj.template",
                    ),
                ),
            ],
            options={
                "db_table": "pz_proj_template_place",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(
                                ("department", None),
                                ("folder", None),
                                ("place_type", "organization"),
                                ("project", None),
                            ),
                            models.Q(
                                ("department__isnull", False),
                                ("folder", None),
                                ("place_type", "department"),
                                ("project", None),
                            ),
                            models.Q(
                                ("department", None),
                                ("folder__isnull", False),
                                ("place_type", "folder"),
                                ("project", None),
                            ),
                            models.Q(
                                ("department", None),
                                ("folder", None),
                                ("place_type", "project"),
                                ("project__isnull", False),
                            ),
                            _connector="OR",
                        ),
                        name="pz_proj_template_place_one_place",
                    ),
                    models.UniqueConstraint(
                        models.F("template"),
                        condition=models.Q(("place_type", "organization")),
                        name="pz_proj_template_place_organization_once",
                    ),
                    models.UniqueConstraint(
                        models.F("template"),
                        models.F("department"),
                        name="pz_proj_template_place_department_once",
                    ),
                    models.UniqueConstraint(
                        models.F("template"),
                        models.F("folder"),
                        name="pz_proj_template_place_folder_once",
                    ),
                    models.UniqueConstraint(
                        models.F("template"),
                        models.F("project"),
                        name="pz_proj_template_place_project_once",
                    ),
                ],
            },
        ),
        migrations.AddConstraint(
            model_name="templateversion",
            constraint=models.UniqueConstraint(
                models.F("template"),
                models.F("number"),
                name="pz_proj_template_version_number_once",
            ),
        ),
        migrations.AddIndex(
            model_name="template",
            index=models.Index(fields=["owner"], name="pz_proj_template_owner"),
        ),
        migrations.AddIndex(
            model_name="template",
            index=models.Index(fields=["kind"], name="pz_proj_template_kind"),
        ),
        migrations.AddConstraint(
            model_name="template",
            constraint=models.CheckConstraint(
                condition=models.Q(("name_ar", ""), ("name_en", ""), _negated=True),
                name="pz_proj_template_has_a_name",
            ),
        ),
    ]
