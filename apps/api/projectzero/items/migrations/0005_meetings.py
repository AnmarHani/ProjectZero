# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import migrations, models
from django.db.models import SET_NULL, F, Q


def base_fields():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def choice(max_length, *choices):
    return models.CharField(
        blank=True, choices=[(each, each.title()) for each in choices], default="", max_length=max_length
    )


def text(max_length):
    return models.CharField(blank=True, default="", max_length=max_length)


class Migration(migrations.Migration):
    dependencies = [
        ("pz_items", "0004_field_roles"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]
    operations = [
        migrations.AddField("ItemType", "key", text(32)),
        migrations.RemoveConstraint("ItemType", "pz_items_type_one_place"),
        migrations.AddConstraint(
            "ItemType",
            models.CheckConstraint(
                condition=Q(key="", project__isnull=False, department=None)
                | Q(key="", project=None, department__isnull=False)
                | Q(~Q(key=""), project=None, department=None),
                name="pz_items_type_one_place",
            ),
        ),
        migrations.AddConstraint(
            "ItemType",
            models.UniqueConstraint(fields=["key"], condition=~Q(key=""), name="pz_items_type_key_once"),
        ),
        migrations.CreateModel(
            name="Meeting",
            fields=[
                *base_fields(),
                (
                    "issue",
                    models.OneToOneField(null=True, on_delete=SET_NULL, related_name="pz_meeting", to="db.issue"),
                ),
                ("starts_at", models.DateTimeField()),
                ("ends_at", models.DateTimeField()),
                ("place_kind", choice(8, "physical", "online", "phone", "other")),
                ("place", text(300)),
                ("join_url", text(2000)),
                ("hosts", models.JSONField(default=list)),
                ("people", models.JSONField(default=list)),
                ("more_people", models.PositiveIntegerField(default=0)),
                ("cancelled_at", models.DateTimeField(null=True)),
                ("cancelled_by", choice(7, "host", "invitee")),
                ("cancel_reason", text(1000)),
                ("moved_at", models.DateTimeField(null=True)),
                ("moved_from", models.DateTimeField(null=True)),
                ("emptied", choice(7, "answers", "people")),
            ],
            options={
                "db_table": "pz_items_meeting",
                "indexes": [models.Index(fields=["starts_at"], name="pz_items_meeting_by_start")],
                "constraints": [
                    models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="pz_items_meeting_ends_later")
                ],
            },
        ),
    ]
