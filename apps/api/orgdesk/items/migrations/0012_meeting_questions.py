# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("od_items", "0011_meeting_source"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="meeting",
            name="no_show",
            field=models.CharField(
                blank=True,
                choices=[("some", "Some"), ("all", "All")],
                default="",
                max_length=4,
            ),
        ),
        migrations.AddField(
            model_name="meeting",
            name="no_show_read_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.CreateModel(
            name="MeetingQuestion",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("ask_after", models.DateTimeField(null=True)),
                ("stopped", models.BooleanField(default=False)),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="questions",
                        to="od_items.meeting",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "od_items_meeting_question",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("meeting", "user"),
                        name="od_items_meeting_question_once",
                    )
                ],
            },
        ),
    ]
