# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def base():
    return [
        (
            "id",
            models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def link(to, on_delete=django.db.models.deletion.CASCADE, field=models.ForeignKey, **more):
    return field(on_delete=on_delete, related_name="+", to=to, **more)


SET_NULL = {"null": True, "on_delete": django.db.models.deletion.SET_NULL}


class Migration(migrations.Migration):
    dependencies = [
        ("pz_proj", "0009_clients"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="budget",
            name="told_share",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.CreateModel(
            name="Health",
            fields=[
                *base(),
                (
                    "status",
                    models.CharField(
                        choices=[("on_track", "On Track"), ("at_risk", "At Risk"), ("late", "Late")], max_length=8
                    ),
                ),
                ("reason", models.CharField(max_length=500)),
                ("chosen_at", models.DateTimeField()),
                ("chosen_by", link(settings.AUTH_USER_MODEL, **SET_NULL)),
                ("project", link("db.project", field=models.OneToOneField)),
            ],
            options={"db_table": "pz_proj_health"},
        ),
        migrations.CreateModel(
            name="OverviewView",
            fields=[
                *base(),
                ("name", models.CharField(max_length=80)),
                ("query", models.CharField(blank=True, default="", max_length=2000)),
                ("user", link(settings.AUTH_USER_MODEL)),
            ],
            options={"db_table": "pz_proj_overview_view", "ordering": ["created_at"]},
        ),
        migrations.CreateModel(
            name="Report",
            fields=[
                *base(),
                (
                    "kind",
                    models.CharField(choices=[("plan", "Plan"), ("progress", "Progress")], max_length=8),
                ),
                ("title", models.CharField(max_length=160)),
                ("options", models.JSONField()),
                (
                    "state",
                    models.CharField(
                        choices=[("waiting", "Waiting"), ("ready", "Ready"), ("failed", "Failed")],
                        default="waiting",
                        max_length=7,
                    ),
                ),
                ("asset", link("db.fileasset", **SET_NULL)),
                ("client", link("pz_proj.client", **SET_NULL)),
                ("made_by", link(settings.AUTH_USER_MODEL, **SET_NULL)),
                ("project", link("db.project")),
            ],
            options={"db_table": "pz_proj_report", "ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="health",
            constraint=models.CheckConstraint(
                condition=models.Q(("reason", ""), _negated=True), name="pz_proj_health_has_a_reason"
            ),
        ),
        migrations.AddConstraint(
            model_name="overviewview",
            constraint=models.UniqueConstraint(fields=("user", "name"), name="pz_proj_overview_view_once"),
        ),
    ]
