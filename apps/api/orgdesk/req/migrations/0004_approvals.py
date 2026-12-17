# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


def base_fields():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def belongs_to(to, related_name="+", **kwargs):
    return models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name=related_name, to=to, **kwargs)


def person():
    return models.ForeignKey(
        db_index=False,
        null=True,
        on_delete=django.db.models.deletion.SET_NULL,
        related_name="+",
        to=settings.AUTH_USER_MODEL,
    )


def choice(max_length, *values, **kwargs):
    choices = [(value, value.replace("_", " ").title()) for value in values]
    return models.CharField(choices=choices, max_length=max_length, **kwargs)


class Migration(migrations.Migration):
    dependencies = [
        ("od_req", "0003_requests"),
        ("od_core", "0004_audit"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="Step",
            fields=[
                *base_fields(),
                ("request", belongs_to("od_req.request", db_index=False)),
                ("cycle", models.PositiveSmallIntegerField()),
                ("number", models.PositiveSmallIntegerField()),
                ("name_en", models.CharField(blank=True, default="", max_length=255)),
                ("name_ar", models.CharField(blank=True, default="", max_length=255)),
                ("rule", choice(3, "all", "any")),
                (
                    "state",
                    choice(
                        9,
                        *("upcoming", "active", "complete", "skipped", "sent_back", "rejected", "cancelled"),
                        default="upcoming",
                    ),
                ),
                ("skip_reason", models.JSONField(null=True)),
                ("flagged_fallback", models.BooleanField(default=False)),
                ("activated_at", models.DateTimeField(null=True)),
                ("completed_at", models.DateTimeField(null=True)),
                ("remind_at", models.DateTimeField(null=True)),
                ("escalate_at", models.DateTimeField(null=True)),
            ],
            options={
                "db_table": "od_req_step",
                "constraints": [
                    models.UniqueConstraint(fields=("request", "cycle", "number"), name="od_req_step_once")
                ],
            },
        ),
        migrations.CreateModel(
            name="Assignment",
            fields=[
                *base_fields(),
                ("request", belongs_to("od_req.request")),
                ("step", belongs_to("od_req.step", "assignments", db_index=False)),
                ("approver", person()),
                ("sources", models.JSONField(default=list)),
                ("stand_in", person()),
                (
                    "state",
                    choice(
                        10,
                        *("upcoming", "waiting", "decided", "superseded", "removed", "cancelled"),
                        default="upcoming",
                    ),
                ),
            ],
            options={
                "db_table": "od_req_assignment",
                "constraints": [
                    models.UniqueConstraint(fields=("step", "approver"), name="od_req_assignment_once")
                ],
                "indexes": [
                    models.Index(fields=["approver", "state"], name="od_req_assignment_approver"),
                    models.Index(fields=["stand_in", "state"], name="od_req_assignment_stand_in"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Decision",
            fields=[
                *base_fields(),
                ("request_id", models.UUIDField()),
                ("step_id", models.UUIDField()),
                ("assignment_id", models.UUIDField(unique=True)),
                ("decided_by", models.UUIDField()),
                ("on_behalf_of", models.UUIDField(null=True)),
                ("decision", choice(9, "approve", "reject", "send_back")),
                ("comment", models.TextField(blank=True, default="")),
                ("also_counts_for", models.JSONField(default=list)),
                ("decided_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "db_table": "od_req_decision",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(decision="approve") | ~Q(comment=""), name="od_req_decision_says_why"
                    )
                ],
            },
        ),
        migrations.RunSQL("SELECT od_g5_protect('od_req_decision')", migrations.RunSQL.noop),
    ]
