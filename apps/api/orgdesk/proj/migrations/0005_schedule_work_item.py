# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("od_proj", "0004_time"),
    ]

    operations = [
        migrations.AddField(
            model_name="schedule",
            name="work_item_id",
            field=models.UUIDField(null=True),
        ),
        migrations.AddIndex(
            model_name="schedule",
            index=models.Index(fields=["work_item_id"], name="od_proj_schedule_work_item"),
        ),
    ]
