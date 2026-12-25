# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

PROTECT = django.db.models.deletion.PROTECT
SET_NULL = django.db.models.deletion.SET_NULL


def link(to, on_delete=PROTECT, **kwargs):
    return models.ForeignKey(on_delete=on_delete, related_name="+", to=to, **kwargs)


def person():
    return link(settings.AUTH_USER_MODEL, SET_NULL, null=True)


class Migration(migrations.Migration):
    dependencies = [
        ("pz_req", "0002_types"),
        ("pz_org", "0003_groups_departments"),
        ("db", "0125_reset_project_deploy_board_identity"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="Request",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "issue",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="+",
                        serialize=False,
                        to="db.issue",
                    ),
                ),
                ("type", link("pz_req.requesttype", db_index=False)),
                ("type_version", link("pz_req.typeversion", null=True)),
                ("department", link("pz_org.department", db_index=False)),
                ("requester", person()),
                ("submitted_by", person()),
                ("status", link("pz_req.status")),
                ("cycle", models.PositiveSmallIntegerField(default=1)),
                ("admins_can_read", models.BooleanField(default=False)),
                ("shared_with_admins_at", models.DateTimeField(null=True)),
                ("shared_by", person()),
                ("idempotency_key", models.CharField(max_length=64, null=True)),
                ("submitted_at", models.DateTimeField(null=True)),
                ("opened_at", models.DateTimeField(null=True)),
                ("resolved_at", models.DateTimeField(null=True)),
                ("closed_at", models.DateTimeField(null=True)),
                ("reopened_from", link("pz_req.request", SET_NULL, null=True)),
                ("blocked", models.BooleanField(default=False)),
            ],
            options={
                "db_table": "pz_req_request",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("submitted_by", "idempotency_key"), name="pz_req_request_sent_once"
                    )
                ],
                "indexes": [
                    models.Index(fields=["department", "status"], name="pz_req_request_queue"),
                    models.Index(fields=["type", "opened_at"], name="pz_req_request_open"),
                ],
            },
        ),
    ]
