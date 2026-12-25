# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta

from django.db import models
from django.db.models import Q

from projectzero.core.models import PzModel
from projectzero.req.models.approval import PartManager
from projectzero.req.models.request import Request


class TargetManager(PartManager):
    def visible_to(self, user_id):
        readable = Request.objects.visible_to(user_id, include_emergency=False)
        return self._rows().filter(minutes__isnull=False, request_id__in=readable.values("pk"))


class Target(PzModel):
    """One clock per configured kind. A priority without a target keeps time but has no result."""

    class Kind(models.TextChoices):
        RESPONSE = "response"
        RESOLUTION = "resolution"

    request = models.ForeignKey(Request, on_delete=models.CASCADE, related_name="+", db_index=False)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    minutes = models.PositiveIntegerField(null=True)
    calendar_id = models.UUIDField()
    started_at = models.DateTimeField()
    # Exact time before the current stretch of work. Round only for display.
    elapsed = models.DurationField(default=timedelta)
    running_since = models.DateTimeField(null=True)
    due_at = models.DateTimeField(null=True)
    warn_at = models.DateTimeField(null=True)
    paused_at = models.DateTimeField(null=True)
    remaining_minutes = models.PositiveIntegerField(null=True)
    warned_at = models.DateTimeField(null=True)
    breached_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    met = models.BooleanField(null=True)

    objects = TargetManager()

    class Meta:
        db_table = "pz_req_target"
        constraints = [models.UniqueConstraint(fields=["request", "kind"], name="pz_req_target_once")]
        indexes = [
            models.Index(
                fields=["warn_at"], condition=Q(completed_at=None, warn_at__isnull=False), name="pz_req_target_warn"
            ),
            models.Index(
                fields=["due_at"], condition=Q(completed_at=None, due_at__isnull=False), name="pz_req_target_due"
            ),
        ]
