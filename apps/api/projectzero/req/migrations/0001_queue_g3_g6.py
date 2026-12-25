# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q

from projectzero.org.guards import apply_sql, revert_sql

STANDARDS = [
    ("draft", "Draft"),
    ("waiting_for_approval", "Waiting For Approval"),
    ("changes_requested", "Changes Requested"),
    ("open", "Open"),
    ("in_progress", "In Progress"),
    ("waiting_for_requester", "Waiting For Requester"),
    ("resolved", "Resolved"),
    ("closed", "Closed"),
    ("rejected", "Rejected"),
    ("cancelled", "Cancelled"),
]


def add_guards(apps, schema_editor):
    for name in ("guard_g3", "guard_g6"):
        apply_sql(schema_editor, name)


def remove_guards(apps, schema_editor):
    for name in ("guard_g3", "guard_g6"):
        revert_sql(schema_editor, name)


class Migration(migrations.Migration):
    dependencies = [
        ("pz_org", "0005_projector_g1"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]
    operations = [
        migrations.CreateModel(
            name="Status",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name_en", models.CharField(blank=True, default="", max_length=255)),
                ("name_ar", models.CharField(blank=True, default="", max_length=255)),
                ("standard", models.CharField(choices=STANDARDS, max_length=21)),
                ("is_system", models.BooleanField(default=False)),
                ("position", models.PositiveSmallIntegerField()),
                (
                    "department",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="+", to="pz_org.department"
                    ),
                ),
                (
                    "state",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT, related_name="+", to="db.state"
                    ),
                ),
            ],
            options={
                "db_table": "pz_req_status",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_req_status_has_a_name"),
                    models.UniqueConstraint(
                        condition=Q(is_system=True),
                        fields=("department", "standard"),
                        name="pz_req_status_one_of_the_system",
                    ),
                ],
            },
        ),
        migrations.RunPython(add_guards, remove_guards),
    ]
