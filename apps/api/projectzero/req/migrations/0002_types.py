# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q

import projectzero.req.models.type


def base_fields():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def link(to, related_name="+", field=models.ForeignKey, **kwargs):
    return field(on_delete=django.db.models.deletion.PROTECT, related_name=related_name, to=to, **kwargs)


class Migration(migrations.Migration):
    dependencies = [
        ("pz_req", "0001_queue_g3_g6"),
        ("pz_items", "0002_types_fields"),
        ("pz_org", "0003_groups_departments"),
        ("pz_core", "0004_audit"),
    ]
    operations = [
        migrations.CreateModel(
            name="RequestType",
            fields=[
                *base_fields(),
                ("item_type", link("pz_items.itemtype", field=models.OneToOneField)),
                ("department", link("pz_org.department")),
                (
                    "state",
                    models.CharField(
                        choices=[("draft", "Draft"), ("published", "Published"), ("retired", "Retired")],
                        default="draft",
                        max_length=9,
                    ),
                ),
                ("draft", models.JSONField(default=projectzero.req.models.type.empty_draft)),
                ("requester_audience", link("pz_org.audience", "requesters_of", null=True)),
                ("resolver_audience", link("pz_org.audience", "resolvers_of", null=True)),
                ("viewer_audience", link("pz_org.audience", "viewers_of", null=True)),
                ("admins_can_read", models.BooleanField(default=False)),
            ],
            options={"db_table": "pz_req_type"},
        ),
        migrations.CreateModel(
            name="TypeVersion",
            fields=[
                *base_fields(),
                ("type", link("pz_req.requesttype", "versions")),
                ("number", models.PositiveIntegerField()),
                ("definition", models.JSONField()),
                ("published_by", models.UUIDField()),
                ("published_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "db_table": "pz_req_type_version",
                "constraints": [
                    models.UniqueConstraint(fields=("type", "number"), name="pz_req_type_version_once")
                ],
            },
        ),
        migrations.AddField(
            model_name="requesttype", name="current_version", field=link("pz_req.typeversion", null=True)
        ),
        migrations.AddConstraint(
            model_name="requesttype",
            constraint=models.CheckConstraint(
                condition=Q(state="draft", current_version=None)
                | (~Q(state="draft") & Q(current_version__isnull=False)),
                name="pz_req_type_draft_until_published",
            ),
        ),
        migrations.RunSQL("SELECT pz_g5_protect('pz_req_type_version')", migrations.RunSQL.noop),
    ]
