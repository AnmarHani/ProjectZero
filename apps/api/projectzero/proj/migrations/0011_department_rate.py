# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_org", "0019_capacity"), ("pz_proj", "0010_reports_and_health")]

    operations = [
        migrations.CreateModel(
            name="DepartmentRate",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("amount", models.DecimalField(decimal_places=3, max_digits=17)),
                ("currency", models.CharField(max_length=3)),
                (
                    "department",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE, related_name="+", to="pz_org.department"
                    ),
                ),
            ],
            options={
                "db_table": "pz_proj_department_rate",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("amount__gte", 0)), name="pz_proj_department_rate_nonnegative"
                    )
                ],
            },
        )
    ]
