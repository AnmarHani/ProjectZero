# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


def _id_and_times():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def _audience():
    return models.ForeignKey(
        null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="pz_org.audience"
    )


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("db", "0125_reset_project_deploy_board_identity"),
        ("pz_org", "0010_teams"),
    ]
    operations = [
        migrations.CreateModel(
            name="Dashboard",
            fields=[
                *_id_and_times(),
                ("name_en", models.CharField(blank=True, default="", max_length=255)),
                ("name_ar", models.CharField(blank=True, default="", max_length=255)),
                (
                    "owner",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                ("filters", models.JSONField(default=dict)),
                ("view_audience", _audience()),
                ("edit_audience", _audience()),
                ("version", models.PositiveIntegerField(default=1)),
                (
                    "project",
                    models.ForeignKey(
                        null=True, on_delete=django.db.models.deletion.CASCADE, related_name="+", to="db.project"
                    ),
                ),
                ("ready_made_key", models.CharField(max_length=64, null=True, unique=True)),
            ],
            options={
                "db_table": "pz_ins_dashboard",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_ins_dashboard_has_a_name")
                ],
            },
        ),
        migrations.CreateModel(
            name="Card",
            fields=[
                *_id_and_times(),
                (
                    "dashboard",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="cards", to="pz_ins.dashboard"
                    ),
                ),
                ("kind", models.CharField(max_length=8)),
                ("title", models.CharField(blank=True, default="", max_length=255)),
                ("spec", models.JSONField()),
                ("layout", models.JSONField()),
                ("version", models.PositiveIntegerField(default=1)),
            ],
            options={"db_table": "pz_ins_card"},
        ),
    ]
