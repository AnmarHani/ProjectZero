# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_items", "0002_types_fields")]
    operations = [
        migrations.AddField("personaltask", "remind_at", models.DateTimeField(null=True)),
        migrations.AddField("personaltask", "reminded_at", models.DateTimeField(null=True)),
        migrations.AddField("personaltask", "repeat", models.JSONField(null=True)),
        migrations.AddField(
            "personaltask",
            "next",
            models.OneToOneField(
                null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="pz_items.personaltask"
            ),
        ),
    ]
