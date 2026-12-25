# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_org", "0018_timezone_choices"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Capacity",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("hours_per_week", models.DecimalField(decimal_places=2, max_digits=5, null=True)),
                ("starts_on", models.DateField()),
                (
                    "person",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="+", to=settings.AUTH_USER_MODEL
                    ),
                ),
            ],
            options={
                "db_table": "pz_org_capacity",
                "constraints": [
                    models.UniqueConstraint(fields=("person", "starts_on"), name="pz_org_capacity_once"),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("hours_per_week", None),
                            models.Q(("hours_per_week__gte", 0), ("hours_per_week__lte", 168)),
                            _connector="OR",
                        ),
                        name="pz_org_capacity_in_a_week",
                    ),
                ],
            },
        )
    ]
