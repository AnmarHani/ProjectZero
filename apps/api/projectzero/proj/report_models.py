# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""How a project is doing, the ways a person looks at all of them, and the PDF reports made of one."""

from django.db import models
from django.db.models import Q

from projectzero.core.models import PzModel
from projectzero.proj.client_models import Client

REASON_LENGTH = 500


class Health(PzModel):
    """What whoever manages the project says about it. Without a row, or without a status, ours is suggested."""

    class Status(models.TextChoices):
        ON_TRACK = "on_track"
        AT_RISK = "at_risk"
        LATE = "late"

    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="+")
    status = models.CharField(max_length=8, choices=Status.choices)
    reason = models.CharField(max_length=REASON_LENGTH)
    chosen_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    chosen_at = models.DateTimeField()

    class Meta:
        db_table = "pz_proj_health"
        constraints = [models.CheckConstraint(condition=~Q(reason=""), name="pz_proj_health_has_a_reason")]


class OverviewView(PzModel):
    """Filters and an order of the overview that a person keeps under a name. Nobody else sees it."""

    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=80)
    query = models.CharField(max_length=2000, blank=True, default="")

    class Meta:
        db_table = "pz_proj_overview_view"
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="pz_proj_overview_view_once")]


class Report(PzModel):
    """A PDF about a project, for a client or for the house. `options` is what the window "New report" sent."""

    class Kind(models.TextChoices):
        PLAN = "plan"
        PROGRESS = "progress"

    class State(models.TextChoices):
        WAITING = "waiting"
        READY = "ready"
        FAILED = "failed"

    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey(Client, null=True, on_delete=models.SET_NULL, related_name="+")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    title = models.CharField(max_length=160)
    options = models.JSONField()
    state = models.CharField(max_length=7, choices=State.choices, default=State.WAITING)
    asset = models.ForeignKey("db.FileAsset", null=True, on_delete=models.SET_NULL, related_name="+")
    made_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "pz_proj_report"
        ordering = ["-created_at"]
