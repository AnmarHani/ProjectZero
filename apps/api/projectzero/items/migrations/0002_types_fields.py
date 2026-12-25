# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q
from django.db.models.functions import Left, Lower

USER = settings.AUTH_USER_MODEL
CASCADE = django.db.models.deletion.CASCADE
PROTECT = django.db.models.deletion.PROTECT
RESTRICT = django.db.models.deletion.RESTRICT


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


def link(to, on_delete=CASCADE, related_name="+", **kwargs):
    return models.ForeignKey(on_delete=on_delete, related_name=related_name, to=to, **kwargs)


def index(*expressions, name):
    return models.Index("field", *expressions, name=f"pz_items_value_by_{name}", include=["issue"])


class Migration(migrations.Migration):
    dependencies = [
        ("pz_items", "0001_personal_task"),
        ("pz_org", "0003_groups_departments"),
        ("db", "0125_reset_project_deploy_board_identity"),
        migrations.swappable_dependency(USER),
    ]
    operations = [
        migrations.CreateModel(
            name="ItemType",
            fields=[
                *base_fields(),
                *name_fields(),
                ("issue_type", models.OneToOneField(on_delete=CASCADE, related_name="+", to="db.issuetype")),
                (
                    "category",
                    models.CharField(
                        choices=[("task", "Task"), ("issue", "Issue"), ("request", "Request")], max_length=7
                    ),
                ),
                ("is_milestone", models.BooleanField(default=False)),
                ("project", link("db.project", null=True)),
                ("department", link("pz_org.department", PROTECT, null=True)),
            ],
            options={
                "db_table": "pz_items_type",
                "constraints": [
                    models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_items_type_has_a_name"),
                    models.CheckConstraint(
                        condition=Q(project__isnull=False, department=None)
                        | Q(project=None, department__isnull=False),
                        name="pz_items_type_one_place",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Field",
            fields=[
                *base_fields(),
                *name_fields(),
                (
                    "scope_type",
                    models.CharField(
                        choices=[
                            ("organization", "Organization"),
                            ("department", "Department"),
                            ("project", "Project"),
                            ("type", "Type"),
                        ],
                        max_length=12,
                    ),
                ),
                ("department", link("pz_org.department", PROTECT, null=True)),
                ("project", link("db.project", null=True)),
                ("item_type", link("pz_items.itemtype", null=True)),
                (
                    "type",
                    models.CharField(
                        choices=[
                            ("text", "Text"),
                            ("long_text", "Long Text"),
                            ("number", "Number"),
                            ("money", "Money"),
                            ("date", "Date"),
                            ("datetime", "Datetime"),
                            ("dropdown", "Dropdown"),
                            ("labels", "Labels"),
                            ("person", "Person"),
                            ("checkbox", "Checkbox"),
                            ("rating", "Rating"),
                            ("progress", "Progress"),
                            ("link", "Link"),
                            ("file", "File"),
                            ("relation", "Relation"),
                            ("formula", "Formula"),
                        ],
                        max_length=9,
                    ),
                ),
                ("help_en", models.TextField(blank=True, default="")),
                ("help_ar", models.TextField(blank=True, default="")),
                ("required", models.BooleanField(default=False)),
                ("default", models.JSONField(null=True)),
                ("config", models.JSONField(default=dict)),
                ("hidden_at", models.DateTimeField(null=True)),
                ("purge_at", models.DateTimeField(null=True)),
            ],
            options={
                "db_table": "pz_items_field",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(scope_type="organization", department=None, project=None, item_type=None)
                        | Q(scope_type="department", department__isnull=False, project=None, item_type=None)
                        | Q(scope_type="project", department=None, project__isnull=False, item_type=None)
                        | Q(scope_type="type", department=None, project=None, item_type__isnull=False),
                        name="pz_items_field_matches_scope",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="FieldOption",
            fields=[
                *base_fields(),
                *name_fields(),
                ("field", link("pz_items.field", related_name="options")),
                ("color", models.CharField(blank=True, default="", max_length=32)),
                ("position", models.PositiveIntegerField(default=0)),
                ("archived", models.BooleanField(default=False)),
            ],
            options={"db_table": "pz_items_field_option"},
        ),
        migrations.CreateModel(
            name="Value",
            fields=[
                *base_fields(),
                ("field", link("pz_items.field", db_index=False)),
                ("issue", link("db.issue", db_index=False, null=True)),
                ("client_id", models.UUIDField(null=True)),
                ("position", models.PositiveIntegerField(default=0)),
                ("value_text", models.TextField(null=True)),
                ("value_number", models.DecimalField(decimal_places=6, max_digits=20, null=True)),
                ("value_date", models.DateField(null=True)),
                ("value_datetime", models.DateTimeField(null=True)),
                ("value_bool", models.BooleanField(null=True)),
                ("value_option", link("pz_items.fieldoption", RESTRICT, db_index=False, null=True)),
                ("value_person", link(USER, db_index=False, null=True)),
                ("value_item", link("db.issue", db_index=False, null=True)),
                ("value_asset", link("db.fileasset", db_index=False, null=True)),
                ("computed", models.BooleanField(default=False)),
                ("error", models.CharField(blank=True, default="", max_length=32)),
            ],
            options={
                "db_table": "pz_items_value",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(issue__isnull=False, client_id=None) | Q(issue=None, client_id__isnull=False),
                        name="pz_items_value_one_owner",
                    ),
                    models.UniqueConstraint(fields=("field", "issue", "position"), name="pz_items_value_once_per_item"),
                    models.UniqueConstraint(
                        fields=("field", "client_id", "position"), name="pz_items_value_once_per_client"
                    ),
                ],
                "indexes": [
                    index("value_number", name="number"),
                    index("value_date", name="date"),
                    index("value_datetime", name="datetime"),
                    index("value_option", name="option"),
                    index("value_person", name="person"),
                    index("value_bool", name="bool"),
                    index("value_item", name="item"),
                    index(Lower(Left("value_text", 64)), name="text"),
                    models.Index(fields=["issue", "field"], name="pz_items_value_of_item"),
                ],
            },
        ),
    ]
