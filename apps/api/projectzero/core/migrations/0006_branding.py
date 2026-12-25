# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models

import projectzero.core.branding_models


def image():
    return models.ForeignKey(
        blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="db.fileasset"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
        ("pz_core", "0005_notify_pref"),
    ]
    operations = [
        migrations.CreateModel(
            name="Branding",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "id",
                    models.UUIDField(
                        default=projectzero.core.branding_models.BRANDING_ID,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("product_name", models.CharField(default="ProjectZero", max_length=64)),
                ("logo_light", image()),
                ("logo_dark", image()),
                ("favicon", image()),
                ("primary_color", models.CharField(blank=True, max_length=7, null=True)),
                ("support_label", models.CharField(blank=True, default="", max_length=100)),
                ("support_target", models.CharField(blank=True, default="", max_length=500)),
                ("help_links", models.JSONField(blank=True, default=list)),
                ("home_shortcuts", models.JSONField(blank=True, default=list)),
                ("version", models.PositiveIntegerField(default=0)),
            ],
            options={
                "db_table": "pz_core_branding",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("id", projectzero.core.branding_models.BRANDING_ID)),
                        name="pz_core_branding_one_row",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("primary_color__regex", "^#[0-9A-F]{6}$")), name="pz_core_branding_colour"
                    ),
                ],
            },
        ),
    ]
