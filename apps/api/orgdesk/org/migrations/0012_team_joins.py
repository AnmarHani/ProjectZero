# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    """Invite links of teams and asking to join them (FR-03.13 to FR-03.16). Teams that exist keep `can_ask` off, so
    no team becomes open to asking without somebody deciding it."""

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("od_org", "0011_department_home"),
    ]

    operations = [
        migrations.AddField("Team", "can_ask", models.BooleanField(default=False)),
        migrations.CreateModel(
            name="TeamLink",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("token_hash", models.CharField(max_length=64, unique=True)),
                ("expires_at", models.DateTimeField()),
                ("revoked_at", models.DateTimeField(null=True)),
                (
                    "created_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "team",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="links", to="od_org.team"
                    ),
                ),
            ],
            options={
                "db_table": "od_org_team_link",
                "constraints": [
                    models.UniqueConstraint(
                        condition=Q(revoked_at=None), fields=("team",), name="od_org_team_link_one_live"
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="TeamJoin",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("email", models.CharField(blank=True, default="", max_length=255)),
                ("display_name", models.CharField(blank=True, default="", max_length=255)),
                ("via", models.CharField(choices=[("link", "Link"), ("ask", "Ask")], max_length=4)),
                (
                    "state",
                    models.CharField(
                        choices=[("waiting", "Waiting"), ("approved", "Approved"), ("declined", "Declined")],
                        default="waiting",
                        max_length=8,
                    ),
                ),
                ("decided_at", models.DateTimeField(null=True)),
                (
                    "decided_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "team",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="joins", to="od_org.team"
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "od_org_team_join",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(user__isnull=False, email="") | Q(user=None) & ~Q(email=""),
                        name="od_org_team_join_person_or_address",
                    ),
                    models.UniqueConstraint(
                        condition=Q(state="waiting", user__isnull=False),
                        fields=("team", "user"),
                        name="od_org_team_join_once",
                    ),
                    models.UniqueConstraint(
                        condition=Q(state="waiting", user=None),
                        fields=("team", "email"),
                        name="od_org_team_join_address_once",
                    ),
                ],
            },
        ),
    ]
