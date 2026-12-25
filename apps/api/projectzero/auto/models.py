# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid

from django.db import models
from django.utils import timezone

from projectzero.core.models import PzModel


class Rule(PzModel):
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    department = models.ForeignKey("pz_org.Department", null=True, on_delete=models.CASCADE, related_name="+")
    author = models.ForeignKey("db.User", on_delete=models.PROTECT, related_name="+")
    name = models.CharField(max_length=255)
    state = models.CharField(max_length=10, default="off")
    stopped_because = models.CharField(max_length=32, null=True)
    trigger = models.JSONField()
    conditions = models.JSONField(default=dict)
    actions = models.JSONField()
    consecutive_failures = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True, default="")
    # The draft of a flow. A rule without `live` still runs from its trigger, conditions and actions.
    graph = models.JSONField(null=True)
    # `updated_at` is the last change of what runs, so saving a draft must not touch it.
    drafted_at = models.DateTimeField(null=True)
    live = models.ForeignKey("pz_auto.Version", null=True, on_delete=models.SET_NULL, related_name="+")
    # The kinds of the triggers in `live`, to find the flows of an event with one query.
    starts = models.JSONField(default=list)
    # How many problems the draft had when it was saved, for the list.
    problems = models.PositiveIntegerField(default=0)

    @property
    def place(self):
        if self.project_id:
            return {"project": self.project_id}
        return {"department": self.department_id} if self.department_id else {"organization": True}

    @property
    def is_classic(self):
        return bool(self.trigger)

    class Meta:
        db_table = "pz_auto_rule"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(project__isnull=False, department__isnull=True)
                | models.Q(project__isnull=True, department__isnull=False)
                | models.Q(project__isnull=True, department__isnull=True, graph__isnull=False),
                name="pz_auto_one_place",
            ),
        ]


class Run(PzModel):
    rule = models.ForeignKey(Rule, on_delete=models.CASCADE, related_name="runs")
    issue_id = models.UUIDField()
    chain_id = models.UUIDField(default=uuid.uuid4)
    depth = models.PositiveSmallIntegerField(default=0)
    outcome = models.CharField(max_length=16)
    error = models.CharField(max_length=64, null=True)
    occasion = models.TextField(null=True)
    started_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pz_auto_run"
        indexes = [
            models.Index(fields=["rule", "-started_at", "-id"], name="pz_auto_run_recent"),
            models.Index(fields=["chain_id"], name="pz_auto_run_chain"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["rule", "issue_id", "occasion"],
                condition=models.Q(occasion__isnull=False),
                name="pz_auto_occasion_once",
            ),
        ]
