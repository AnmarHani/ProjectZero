# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


def between(least, most):
    return [django.core.validators.MinValueValidator(least), django.core.validators.MaxValueValidator(most)]


class Migration(migrations.Migration):
    dependencies = [("od_items", "0006_second_names"), ("db", "0125_reset_project_deploy_board_identity")]
    operations = [
        migrations.CreateModel(
            name="StickyPin",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "sticky",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE, related_name="od_pin", to="db.sticky"
                    ),
                ),
                ("x", models.FloatField(default=1, validators=between(0, 1))),
                ("y", models.FloatField(default=0, validators=between(0, 1))),
                ("width", models.PositiveSmallIntegerField(default=280, validators=between(180, 5000))),
                ("height", models.PositiveSmallIntegerField(default=240, validators=between(120, 5000))),
                ("order", models.PositiveIntegerField(default=0)),
                ("folded", models.BooleanField(default=False)),
            ],
            options={"db_table": "od_items_sticky_pin"},
        ),
    ]
