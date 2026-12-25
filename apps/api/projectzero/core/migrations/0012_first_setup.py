# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import migrations, models

SETUP_CODE_ID = uuid.UUID("00000000-0000-4000-8000-000000000003")


class Migration(migrations.Migration):
    dependencies = [
        ("pz_core", "0011_own_samples"),
    ]
    operations = [
        migrations.AddField(
            model_name="orgsettings", name="setup", field=models.JSONField(blank=True, default=dict)
        ),
        migrations.CreateModel(
            name="SetupCode",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "id",
                    models.UUIDField(default=SETUP_CODE_ID, editable=False, primary_key=True, serialize=False),
                ),
                ("code_hash", models.CharField(max_length=64)),
                ("wrong", models.PositiveSmallIntegerField(default=0)),
                ("locked_until", models.DateTimeField(blank=True, null=True)),
            ],
            options={"db_table": "pz_core_setup_code"},
        ),
        migrations.AddConstraint(
            model_name="setupcode",
            constraint=models.CheckConstraint(
                condition=models.Q(("id", SETUP_CODE_ID)), name="pz_core_setup_code_one_row"
            ),
        ),
    ]
