# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

USER = settings.AUTH_USER_MODEL


def base_fields():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def name_fields():
    return [
        ("name_en", models.CharField(blank=True, default="", max_length=255)),
        ("name_ar", models.CharField(blank=True, default="", max_length=255)),
    ]


def link(to, related_name="+", on_delete=django.db.models.deletion.CASCADE, **kwargs):
    return models.ForeignKey(on_delete=on_delete, related_name=related_name, to=to, **kwargs)


class Migration(migrations.Migration):
    dependencies = [
        ("od_org", "0002_people"),
        ("db", "0125_reset_project_deploy_board_identity"),
        migrations.swappable_dependency(USER),
    ]
    operations = [
        migrations.CreateModel(
            name="Group",
            fields=[*base_fields(), *name_fields()],
            options={
                "db_table": "od_org_group",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="od_org_group_has_a_name")
                ],
            },
        ),
        migrations.CreateModel(
            name="GroupMember",
            fields=[*base_fields(), ("group", link("od_org.group", "members")), ("user", link(USER))],
            options={
                "db_table": "od_org_group_member",
                "constraints": [models.UniqueConstraint(fields=("group", "user"), name="od_org_group_member_once")],
            },
        ),
        migrations.CreateModel(
            name="Department",
            fields=[
                *base_fields(),
                *name_fields(),
                ("code", models.CharField(max_length=6, unique=True)),
                (
                    "queue_project",
                    models.OneToOneField(
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="db.project",
                    ),
                ),
                ("calendar_id", models.UUIDField(null=True)),
            ],
            options={
                "db_table": "od_org_department",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="od_org_department_has_a_name"),
                    models.CheckConstraint(condition=Q(code__regex=r"^[A-Z0-9]{2,6}$"), name="od_org_department_code"),
                ],
            },
        ),
        migrations.CreateModel(
            name="DepartmentMember",
            fields=[*base_fields(), ("department", link("od_org.department", "members")), ("user", link(USER))],
            options={
                "db_table": "od_org_department_member",
                "constraints": [
                    models.UniqueConstraint(fields=("department", "user"), name="od_org_department_member_once")
                ],
            },
        ),
        migrations.CreateModel(
            name="Audience",
            fields=base_fields(),
            options={"db_table": "od_org_audience"},
        ),
        migrations.CreateModel(
            name="AudienceEntry",
            fields=[
                *base_fields(),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("everyone", "Everyone"),
                            ("person", "Person"),
                            ("group", "Group"),
                            ("department", "Department"),
                        ],
                        max_length=10,
                    ),
                ),
                ("audience", link("od_org.audience", "entries")),
                ("user", link(USER, null=True)),
                ("group", link("od_org.group", "audience_entries", django.db.models.deletion.PROTECT, null=True)),
                (
                    "department",
                    link("od_org.department", "audience_entries", django.db.models.deletion.PROTECT, null=True),
                ),
            ],
            options={
                "db_table": "od_org_audience_entry",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(kind="everyone", user=None, group=None, department=None)
                        | Q(kind="person", user__isnull=False, group=None, department=None)
                        | Q(kind="group", user=None, group__isnull=False, department=None)
                        | Q(kind="department", user=None, group=None, department__isnull=False),
                        name="od_org_audience_entry_matches_kind",
                    ),
                    models.UniqueConstraint(
                        fields=("audience", "user", "group", "department"),
                        name="od_org_audience_entry_once",
                        nulls_distinct=False,
                    ),
                ],
            },
        ),
    ]
