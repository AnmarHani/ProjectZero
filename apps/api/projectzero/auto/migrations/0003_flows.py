# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The tables of flows.

On the way back everything that was made as a flow is deleted, because the tables before cannot hold it: also what was
published out of an older rule. Older rules that were never published as a flow stay as they are."""

import django.contrib.postgres.indexes
import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


def _own():
    return [
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def _rule(name):
    return models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name=name, to="pz_auto.rule")


def _author():
    return models.ForeignKey(
        on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL
    )


# In this order, because nothing here is deleted by itself with what it belongs to.
DELETE_FLOWS = (
    "UPDATE pz_auto_rule SET live_id = NULL",
    "DELETE FROM pz_auto_approval",
    "DELETE FROM pz_auto_step",
    "DELETE FROM pz_auto_flow_run",
    "DELETE FROM pz_auto_version",
    "DELETE FROM pz_auto_hook",
    "DELETE FROM pz_auto_timer",
    "DELETE FROM pz_auto_run WHERE rule_id IN (SELECT id FROM pz_auto_rule WHERE trigger = '{}')",
    "DELETE FROM pz_auto_rule WHERE trigger = '{}'",
    # Checks that wait for the end of the transaction would keep the tables from being changed.
    "SET CONSTRAINTS ALL IMMEDIATE",
)


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("pz_auto", "0002_change_event"),
    ]

    operations = [
        migrations.CreateModel(
            name="Version",
            fields=[
                *_own(),
                ("number", models.PositiveIntegerField(null=True)),
                ("name", models.CharField(max_length=255)),
                ("graph", models.JSONField()),
                ("author", _author()),
                ("rule", _rule("versions")),
            ],
            options={"db_table": "pz_auto_version"},
        ),
        migrations.AddField("rule", "description", models.TextField(blank=True, default="")),
        migrations.AddField("rule", "graph", models.JSONField(null=True)),
        migrations.AddField("rule", "drafted_at", models.DateTimeField(null=True)),
        migrations.AddField("rule", "starts", models.JSONField(default=list)),
        migrations.AddField("rule", "problems", models.PositiveIntegerField(default=0)),
        migrations.AddField(
            "rule",
            "live",
            models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="pz_auto.version"
            ),
        ),
        migrations.RemoveConstraint("rule", "pz_auto_one_place"),
        migrations.AddConstraint(
            "rule",
            models.CheckConstraint(
                condition=models.Q(
                    models.Q(("department__isnull", True), ("project__isnull", False)),
                    models.Q(("department__isnull", False), ("project__isnull", True)),
                    models.Q(("department__isnull", True), ("graph__isnull", False), ("project__isnull", True)),
                    _connector="OR",
                ),
                name="pz_auto_one_place",
            ),
        ),
        migrations.CreateModel(
            name="FlowRun",
            fields=[
                *_own(),
                ("source", models.CharField(max_length=10)),
                ("trigger_node", models.CharField(max_length=12)),
                ("event", models.JSONField(default=dict)),
                ("issue_id", models.UUIDField(null=True)),
                ("input", models.JSONField(null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "Running"),
                            ("waiting", "Waiting"),
                            ("done", "Done"),
                            ("failed", "Failed"),
                            ("stopped", "Stopped"),
                            ("cancelled", "Cancelled"),
                        ],
                        default="waiting",
                        max_length=10,
                    ),
                ),
                ("error", models.CharField(max_length=64, null=True)),
                ("chain_id", models.UUIDField(default=uuid.uuid4)),
                ("depth", models.PositiveSmallIntegerField(default=0)),
                ("occasion", models.TextField(null=True)),
                ("tokens", models.JSONField(default=list)),
                ("loops", models.JSONField(default=dict)),
                ("steps_used", models.PositiveIntegerField(default=0)),
                ("preview", models.BooleanField(default=False)),
                ("until", models.CharField(max_length=12, null=True)),
                ("due_at", models.DateTimeField(null=True)),
                ("started_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("finished_at", models.DateTimeField(null=True)),
                ("author", _author()),
                ("rule", _rule("flow_runs")),
                (
                    "version",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="+", to="pz_auto.version"
                    ),
                ),
            ],
            options={"db_table": "pz_auto_flow_run"},
        ),
        migrations.CreateModel(
            name="Step",
            fields=[
                *_own(),
                ("node", models.CharField(max_length=12)),
                ("path", models.CharField(blank=True, default="", max_length=100)),
                ("attempt", models.PositiveSmallIntegerField(default=0)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "Running"),
                            ("waiting", "Waiting"),
                            ("done", "Done"),
                            ("failed", "Failed"),
                        ],
                        default="running",
                        max_length=10,
                    ),
                ),
                ("port", models.CharField(max_length=40, null=True)),
                ("input", models.JSONField(null=True)),
                ("output", models.JSONField(null=True)),
                ("error", models.CharField(max_length=64, null=True)),
                ("error_text", models.TextField(blank=True, default="")),
                ("started_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("finished_at", models.DateTimeField(null=True)),
                ("due_at", models.DateTimeField(null=True)),
                (
                    "run",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="steps", to="pz_auto.flowrun"
                    ),
                ),
            ],
            options={"db_table": "pz_auto_step"},
        ),
        migrations.CreateModel(
            name="Approval",
            fields=[
                *_own(),
                ("people", models.JSONField()),
                ("need", models.CharField(max_length=3)),
                ("title", models.CharField(max_length=255)),
                ("text", models.TextField(blank=True, default="")),
                ("answers", models.JSONField(default=dict)),
                ("closed_at", models.DateTimeField(null=True)),
                (
                    "step",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE, related_name="approval", to="pz_auto.step"
                    ),
                ),
            ],
            options={"db_table": "pz_auto_approval"},
        ),
        migrations.CreateModel(
            name="Hook",
            fields=[
                *_own(),
                ("node", models.CharField(max_length=12)),
                ("key_hash", models.CharField(max_length=64, unique=True)),
                ("key", models.TextField()),
                ("rule", _rule("hooks")),
            ],
            options={"db_table": "pz_auto_hook"},
        ),
        migrations.CreateModel(
            name="Timer",
            fields=[
                *_own(),
                ("node", models.CharField(max_length=12)),
                ("next_at", models.DateTimeField(db_index=True)),
                ("rule", _rule("timers")),
            ],
            options={"db_table": "pz_auto_timer"},
        ),
        migrations.AddConstraint(
            "version", models.UniqueConstraint(fields=("rule", "number"), name="pz_auto_version_number")
        ),
        migrations.AddIndex(
            "flowrun", models.Index(fields=["rule", "-started_at", "-id"], name="pz_auto_flow_run_recent")
        ),
        migrations.AddIndex("flowrun", models.Index(fields=["chain_id"], name="pz_auto_flow_run_chain")),
        migrations.AddIndex(
            "flowrun",
            models.Index(
                condition=models.Q(("status__in", ("running", "waiting"))),
                fields=["status", "due_at"],
                name="pz_auto_flow_run_open",
            ),
        ),
        migrations.AddConstraint(
            "flowrun",
            models.UniqueConstraint(
                condition=models.Q(("occasion__isnull", False)),
                fields=("rule", "occasion"),
                name="pz_auto_flow_run_once",
            ),
        ),
        migrations.AddConstraint(
            "step", models.UniqueConstraint(fields=("run", "node", "path", "attempt"), name="pz_auto_step_once")
        ),
        migrations.AddIndex(
            "approval",
            django.contrib.postgres.indexes.GinIndex(fields=["people"], name="pz_auto_approval_people"),
        ),
        migrations.AddConstraint(
            "hook", models.UniqueConstraint(fields=("rule", "node"), name="pz_auto_hook_one_per_step")
        ),
        migrations.AddConstraint(
            "timer", models.UniqueConstraint(fields=("rule", "node"), name="pz_auto_timer_one_per_step")
        ),
        # The last one, so that it is the first on the way back.
        migrations.RunSQL(migrations.RunSQL.noop, DELETE_FLOWS),
    ]
