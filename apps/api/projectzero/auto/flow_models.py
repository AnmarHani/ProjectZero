# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid

from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils import timezone

from projectzero.auto.models import Rule
from projectzero.core.models import PzModel
from projectzero.org import automation_account, people


class Version(PzModel):
    """A graph that never changes again. A run keeps the one it began with."""

    rule = models.ForeignKey(Rule, on_delete=models.CASCADE, related_name="versions")
    # None for a draft that was only tested.
    number = models.PositiveIntegerField(null=True)
    # What it is called in what it writes for its author. A new name of the automation waits for the next publishing.
    name = models.CharField(max_length=255)
    graph = models.JSONField()
    author = models.ForeignKey("db.User", on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "pz_auto_version"
        constraints = [models.UniqueConstraint(fields=["rule", "number"], name="pz_auto_version_number")]


class FlowRun(PzModel):
    class Status(models.TextChoices):
        RUNNING = "running"
        WAITING = "waiting"
        DONE = "done"
        FAILED = "failed"
        STOPPED = "stopped"
        CANCELLED = "cancelled"

    OPEN = (Status.RUNNING, Status.WAITING)

    rule = models.ForeignKey(Rule, on_delete=models.CASCADE, related_name="flow_runs")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="+")
    # Whose rights it has, and who may read its data.
    author = models.ForeignKey("db.User", on_delete=models.PROTECT, related_name="+")
    # event, schedule, webhook, manual or test
    source = models.CharField(max_length=10)
    trigger_node = models.CharField(max_length=12)
    # What happened, in IDs. The first job reads what the trigger gives out of it, as the author sees it.
    event = models.JSONField(default=dict)
    issue_id = models.UUIDField(null=True)
    # None until that job has run.
    input = models.JSONField(null=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)
    error = models.CharField(max_length=64, null=True)
    chain_id = models.UUIDField(default=uuid.uuid4)
    depth = models.PositiveSmallIntegerField(default=0)
    occasion = models.TextField(null=True)
    tokens = models.JSONField(default=list)
    loops = models.JSONField(default=dict)
    steps_used = models.PositiveIntegerField(default=0)
    preview = models.BooleanField(default=False)
    # The step a test ends with.
    until = models.CharField(max_length=12, null=True)
    # When it goes on by itself. None while it waits for its turn.
    due_at = models.DateTimeField(null=True)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)

    @property
    def is_open(self):
        return self.status in self.OPEN

    @property
    def starter(self):
        """Who started it by hand, if somebody did who still works here."""
        if self.source == "test":
            return self.author
        return people.active().filter(id=self.event.get("by")).first() if self.source == "manual" else None

    def shown(self, name):
        """Whose name stands on what a step writes. Only of those who had a part in it, because nobody should seem to
        have done what they have not."""
        if name == "owner":
            return self.author
        return (self.starter if name == "starter" else None) or automation_account.account()

    class Meta:
        db_table = "pz_auto_flow_run"
        indexes = [
            models.Index(fields=["rule", "-started_at", "-id"], name="pz_auto_flow_run_recent"),
            models.Index(fields=["chain_id"], name="pz_auto_flow_run_chain"),
            models.Index(
                fields=["status", "due_at"],
                condition=models.Q(status__in=("running", "waiting")),
                name="pz_auto_flow_run_open",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["rule", "occasion"],
                condition=models.Q(occasion__isnull=False),
                name="pz_auto_flow_run_once",
            ),
        ]


class Step(PzModel):
    """One step of one run, in one turn of a loop, tried once."""

    class Status(models.TextChoices):
        RUNNING = "running"
        WAITING = "waiting"
        DONE = "done"
        FAILED = "failed"

    run = models.ForeignKey(FlowRun, on_delete=models.CASCADE, related_name="steps")
    node = models.CharField(max_length=12)
    # Where it is in loops, such as "n3:0/n7:2".
    path = models.CharField(max_length=100, blank=True, default="")
    attempt = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    port = models.CharField(max_length=40, null=True)
    input = models.JSONField(null=True)
    output = models.JSONField(null=True)
    error = models.CharField(max_length=64, null=True)
    error_text = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)
    due_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_auto_step"
        constraints = [models.UniqueConstraint(fields=["run", "node", "path", "attempt"], name="pz_auto_step_once")]


class Approval(PzModel):
    step = models.OneToOneField(Step, on_delete=models.CASCADE, related_name="approval")
    # The IDs of those who were asked.
    people = models.JSONField()
    need = models.CharField(max_length=3)
    title = models.CharField(max_length=255)
    text = models.TextField(blank=True, default="")
    # {ID: {"approve", "note", "at"}}
    answers = models.JSONField(default=dict)
    closed_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_auto_approval"
        indexes = [GinIndex(fields=["people"], name="pz_auto_approval_people")]


class Hook(PzModel):
    """The address that starts a flow from outside. Whoever has the key may start it."""

    rule = models.ForeignKey(Rule, on_delete=models.CASCADE, related_name="hooks")
    node = models.CharField(max_length=12)
    key_hash = models.CharField(max_length=64, unique=True)
    # Encrypted, because managers can copy the address again.
    key = models.TextField()

    class Meta:
        db_table = "pz_auto_hook"
        constraints = [models.UniqueConstraint(fields=["rule", "node"], name="pz_auto_hook_one_per_step")]


class Timer(PzModel):
    rule = models.ForeignKey(Rule, on_delete=models.CASCADE, related_name="timers")
    node = models.CharField(max_length=12)
    next_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "pz_auto_timer"
        constraints = [models.UniqueConstraint(fields=["rule", "node"], name="pz_auto_timer_one_per_step")]


class Connection(PzModel):
    """A way into another service, with its secret. It belongs to a person, a department or the organization."""

    class State(models.TextChoices):
        OK = "ok"
        NEEDS_SECRET = "needs_secret"
        NEEDS_SIGN_IN = "needs_sign_in"
        # The last check did not work. It may work the next time, so steps still try.
        FAILED = "failed"

    # One of `flow.connections.KINDS`, or `google_forms`: an account that only the person uses, outside of automations.
    kind = models.CharField(max_length=20)
    name = models.CharField(max_length=100)
    # Without a person and without a department it belongs to the organization.
    owner = models.ForeignKey("db.User", on_delete=models.CASCADE, null=True, related_name="+")
    department = models.ForeignKey("pz_org.Department", on_delete=models.CASCADE, null=True, related_name="+")
    # The only servers that get the secret, as "host" or "host:port".
    hosts = models.JSONField(default=list)
    # The name of the account (`basic`) or of the header (`header`), and who signed in at Google or Microsoft.
    account = models.CharField(max_length=255, blank=True, default="")
    # Encrypted. For Google and Microsoft it is JSON with the tokens.
    secret = models.TextField(blank=True, default="")
    state = models.CharField(max_length=16, choices=State.choices)
    # Why the last check or call did not work: a code of `flows.problem`.
    problem = models.CharField(max_length=64, null=True)
    checked_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_auto_connection"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(owner=None) | models.Q(department=None), name="pz_auto_connection_one_place"
            )
        ]
