# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_items", "0005_meetings")]
    operations = [
        migrations.CreateModel(
            name="SecondName",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("kind", models.CharField(max_length=16)),
                ("thing_id", models.UUIDField()),
                ("name_ar", models.CharField(max_length=255)),
            ],
            options={
                "db_table": "pz_items_second_name",
                "constraints": [
                    models.UniqueConstraint(fields=["kind", "thing_id"], name="pz_items_second_name_once")
                ],
            },
        ),
    ]
