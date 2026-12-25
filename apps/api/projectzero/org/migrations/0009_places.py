# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q
from django.db.models.functions import Lower


def dates():
    return [
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def link(to, on_delete=django.db.models.deletion.PROTECT, **kwargs):
    return models.ForeignKey(on_delete=on_delete, related_name="+", to=to, **kwargs)


def once(name):
    return models.UniqueConstraint(
        "department", Lower(name), condition=~Q(**{name: ""}), name=f"pz_org_folder_{name}_once"
    )


class Migration(migrations.Migration):
    """Writes no rows: every project that is there stays shared."""

    dependencies = [("pz_org", "0008_totp"), ("db", "0125_reset_project_deploy_board_identity")]
    operations = [
        migrations.CreateModel(
            name="Folder",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                *dates(),
                ("name_en", models.CharField(blank=True, default="", max_length=255)),
                ("name_ar", models.CharField(blank=True, default="", max_length=255)),
                ("department", link("pz_org.department")),
                ("sort_order", models.PositiveIntegerField(default=0)),
            ],
            options={
                "db_table": "pz_org_folder",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_org_folder_has_a_name"),
                    once("name_en"),
                    once("name_ar"),
                ],
            },
        ),
        migrations.CreateModel(
            name="ProjectPlace",
            fields=[
                *dates(),
                (
                    "project",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="+",
                        serialize=False,
                        to="db.project",
                    ),
                ),
                ("department", link("pz_org.department", null=True)),
                ("folder", link("pz_org.folder", django.db.models.deletion.SET_NULL, null=True)),
                (
                    "kind",
                    models.CharField(
                        choices=[("project", "Project"), ("list", "List")], default="project", max_length=7
                    ),
                ),
                ("sort_order", models.PositiveIntegerField(default=0)),
            ],
            options={
                "db_table": "pz_org_project_place",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(folder=None) | Q(department__isnull=False),
                        name="pz_org_project_place_folder_in_department",
                    )
                ],
            },
        ),
    ]
