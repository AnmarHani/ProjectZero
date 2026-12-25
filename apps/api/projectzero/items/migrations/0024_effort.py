# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("db", "0125_reset_project_deploy_board_identity"), ("pz_items", "0023_task_import")]

    operations = [
        migrations.CreateModel(
            name="Effort",
            fields=[
                (
                    "issue",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="pz_effort",
                        serialize=False,
                        to="db.issue",
                    ),
                ),
                ("minutes", models.PositiveIntegerField()),
            ],
            options={
                "db_table": "pz_items_effort",
                "constraints": [
                    models.CheckConstraint(condition=models.Q(("minutes__gt", 0)), name="pz_items_effort_positive")
                ],
            },
        )
    ]
