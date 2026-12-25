# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import migrations, models
from django.db.models import CASCADE, PROTECT


class Migration(migrations.Migration):
    dependencies = [("pz_items", "0003_personal_reminder_repeat"), ("pz_org", "0004_roles_grants")]
    operations = [
        migrations.CreateModel(
            name="FieldRole",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("can_view", models.BooleanField(default=False)),
                ("can_edit", models.BooleanField(default=False)),
                ("field", models.ForeignKey(on_delete=CASCADE, related_name="roles", to="pz_items.field")),
                ("role", models.ForeignKey(on_delete=PROTECT, related_name="+", to="pz_org.role")),
            ],
            options={
                "db_table": "pz_items_field_role",
                "constraints": [
                    models.UniqueConstraint(fields=["field", "role"], name="pz_items_field_role_once")
                ],
            },
        ),
    ]
