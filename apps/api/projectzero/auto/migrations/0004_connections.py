# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("pz_org", "0018_timezone_choices"),
        ("pz_auto", "0003_flows"),
    ]

    operations = [
        migrations.CreateModel(
            name="Connection",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("kind", models.CharField(max_length=20)),
                ("name", models.CharField(max_length=100)),
                ("hosts", models.JSONField(default=list)),
                ("account", models.CharField(blank=True, default="", max_length=255)),
                ("secret", models.TextField(blank=True, default="")),
                (
                    "state",
                    models.CharField(
                        choices=[
                            ("ok", "Ok"),
                            ("needs_secret", "Needs Secret"),
                            ("needs_sign_in", "Needs Sign In"),
                            ("failed", "Failed"),
                        ],
                        max_length=16,
                    ),
                ),
                ("problem", models.CharField(max_length=64, null=True)),
                ("checked_at", models.DateTimeField(null=True)),
                (
                    "department",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="pz_org.department",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"db_table": "pz_auto_connection"},
        ),
        migrations.AddConstraint(
            "connection",
            models.CheckConstraint(
                condition=models.Q(("owner", None), ("department", None), _connector="OR"),
                name="pz_auto_connection_one_place",
            ),
        ),
        migrations.AddIndex("run", models.Index(fields=["chain_id"], name="pz_auto_run_chain")),
    ]
