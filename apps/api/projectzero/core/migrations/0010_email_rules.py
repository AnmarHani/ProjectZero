# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pz_core", "0009_product_name"),
    ]
    operations = [
        migrations.CreateModel(
            name="EmailRule",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("kind", models.CharField(max_length=64, unique=True)),
                (
                    "state",
                    models.CharField(
                        choices=[("off", "Off"), ("optional", "Optional"), ("required", "Required")], max_length=8
                    ),
                ),
            ],
            options={"db_table": "pz_core_email_rule"},
        ),
    ]
