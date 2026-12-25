# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.contrib.postgres.fields
from django.conf import settings
from django.db import migrations, models
from django.db.models import CASCADE, PROTECT, SET_NULL, Q

USER = settings.AUTH_USER_MODEL


def base_fields():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def link(to, on_delete, related_name="+", **kwargs):
    return models.ForeignKey(on_delete=on_delete, related_name=related_name, to=to, **kwargs)


class Migration(migrations.Migration):
    """The built-in roles are added after every migration, by `projectzero.org.roles.seed`."""

    dependencies = [
        ("pz_org", "0003_groups_departments"),
        ("db", "0125_reset_project_deploy_board_identity"),
        migrations.swappable_dependency(USER),
    ]
    operations = [
        migrations.CreateModel(
            name="Role",
            fields=[
                *base_fields(),
                ("name_en", models.CharField(blank=True, default="", max_length=255)),
                ("name_ar", models.CharField(blank=True, default="", max_length=255)),
                ("key", models.CharField(max_length=32, null=True, unique=True)),
                ("place_type", models.CharField(max_length=12)),
                (
                    "permissions",
                    django.contrib.postgres.fields.ArrayField(base_field=models.TextField(), size=None),
                ),
                ("tier", models.PositiveSmallIntegerField(null=True)),
                ("is_builtin", models.BooleanField(default=False)),
            ],
            options={
                "db_table": "pz_org_role",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_org_role_has_a_name"),
                    models.CheckConstraint(
                        condition=Q(place_type__in=("organization", "department"), tier=None)
                        | Q(place_type="project", tier__isnull=False, tier__in=(5, 15, 20)),
                        name="pz_org_role_tier_matches_place",
                    ),
                    models.CheckConstraint(
                        condition=Q(is_builtin=True, key__isnull=False) | Q(is_builtin=False, key=None),
                        name="pz_org_role_key_is_builtin",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Grant",
            fields=[
                *base_fields(),
                ("place_type", models.CharField(max_length=12)),
                ("revoked_at", models.DateTimeField(null=True)),
                ("audience", link("pz_org.audience", PROTECT, "grants")),
                ("created_by", link(USER, SET_NULL, null=True)),
                ("department", link("pz_org.department", PROTECT, "grants", null=True)),
                ("project", link("db.project", CASCADE, null=True)),
                ("role", link("pz_org.role", PROTECT, "grants")),
            ],
            options={
                "db_table": "pz_org_grant",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(place_type="organization", department=None, project=None)
                        | Q(place_type="department", department__isnull=False, project=None)
                        | Q(place_type="project", department=None, project__isnull=False),
                        name="pz_org_grant_matches_place_type",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="ItemAccess",
            fields=[
                *base_fields(),
                ("reason", models.TextField()),
                ("expires_at", models.DateTimeField()),
                ("granted_by", link(USER, SET_NULL, null=True)),
                ("issue", link("db.issue", CASCADE)),
                ("user", link(USER, CASCADE, db_index=False)),
            ],
            options={
                "db_table": "pz_org_item_access",
                "indexes": [models.Index(fields=["user", "issue"], name="pz_org_item_access_user_issue")],
            },
        ),
    ]
