# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pz_req", "0010_service_reporting"),
    ]

    operations = [
        migrations.CreateModel(
            name="HelpLink",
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
                ("title_en", models.CharField(blank=True, default="", max_length=80)),
                ("title_ar", models.CharField(blank=True, default="", max_length=80)),
                ("url", models.CharField(max_length=500)),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                (
                    "type",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="help_links",
                        to="pz_req.requesttype",
                    ),
                ),
            ],
            options={
                "db_table": "pz_req_help_link",
                "ordering": ["sort_order", "created_at"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("title_ar", ""), ("title_en", ""), _negated=True),
                        name="pz_req_help_link_has_a_title",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("url__startswith", "https://")),
                        name="pz_req_help_link_https",
                    ),
                ],
            },
        ),
    ]
