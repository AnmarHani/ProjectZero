# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_items", "0010_calendly_links")]
    operations = [
        migrations.AddField(
            model_name="meeting",
            name="join_state",
            field=models.CharField(
                blank=True, choices=[("pending", "Pending"), ("failed", "Failed")], default="", max_length=7
            ),
        ),
        migrations.AddField(
            model_name="meeting",
            name="source_event",
            field=models.CharField(max_length=300, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="meeting",
            name="source_type",
            field=models.CharField(blank=True, default="", max_length=300),
        ),
        migrations.AddField(
            model_name="meeting",
            name="source_updated_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name="meeting",
            name="source_people",
            field=models.PositiveIntegerField(default=0),
        ),
    ]
