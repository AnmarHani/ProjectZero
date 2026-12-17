# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from orgdesk.core.models import OdModel
from orgdesk.req.models.base import ScopedManager
from orgdesk.req.models.request import Request


class PartManager(ScopedManager):
    """For a table whose rows belong to requests."""

    def visible_to(self, user_id):
        return self._rows().filter(request_id__in=Request.objects.visible_to(user_id).values("pk"))

    def of(self, *requests):
        """For requests that the caller has from `visible_to` or keeps locked."""
        return self._rows().filter(request_id__in=[request.pk for request in requests])


class AssignmentManager(PartManager):
    def asked(self, user_id):
        """Where it is or was the turn of this person. Nobody learns that a later step would ask them."""
        return self._rows().filter(approver=user_id, step__activated_at__isnull=False)


class Step(OdModel):
    """One approval step of one request. All of them are written each time it is sent."""

    class Rule(models.TextChoices):
        ALL = "all"
        ANY = "any"

    class State(models.TextChoices):
        UPCOMING = "upcoming"
        ACTIVE = "active"
        COMPLETE = "complete"
        SKIPPED = "skipped"
        SENT_BACK = "sent_back"
        REJECTED = "rejected"
        # The request was over before this step was.
        CANCELLED = "cancelled"

    request = models.ForeignKey(Request, on_delete=models.CASCADE, related_name="+", db_index=False)
    cycle = models.PositiveSmallIntegerField()
    number = models.PositiveSmallIntegerField()
    name_en = models.CharField(max_length=255, blank=True, default="")
    name_ar = models.CharField(max_length=255, blank=True, default="")
    rule = models.CharField(max_length=3, choices=Rule.choices)
    state = models.CharField(max_length=9, choices=State.choices, default=State.UPCOMING)
    skip_reason = models.JSONField(null=True)
    # None of its own approvers could decide, so others were asked.
    flagged_fallback = models.BooleanField(default=False)
    activated_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    remind_at = models.DateTimeField(null=True)
    escalate_at = models.DateTimeField(null=True)

    objects = PartManager()

    class Meta:
        db_table = "od_req_step"
        constraints = [models.UniqueConstraint(fields=["request", "cycle", "number"], name="od_req_step_once")]


class Assignment(OdModel):
    """One person who is asked at one step."""

    class State(models.TextChoices):
        # The step has not begun. The requester sees who it will be, the person sees nothing.
        UPCOMING = "upcoming"
        WAITING = "waiting"
        DECIDED = "decided"
        # Somebody else decided.
        SUPERSEDED = "superseded"
        REMOVED = "removed"
        CANCELLED = "cancelled"

    request = models.ForeignKey(Request, on_delete=models.CASCADE, related_name="+")
    step = models.ForeignKey(Step, on_delete=models.CASCADE, related_name="assignments", db_index=False)
    approver = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)
    # The lines of the step that lead to this person, as `approvers` found them.
    sources = models.JSONField(default=list)
    stand_in = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)
    state = models.CharField(max_length=10, choices=State.choices, default=State.UPCOMING)

    objects = AssignmentManager()

    class Meta:
        db_table = "od_req_assignment"
        constraints = [models.UniqueConstraint(fields=["step", "approver"], name="od_req_assignment_once")]
        indexes = [
            models.Index(fields=["approver", "state"], name="od_req_assignment_approver"),
            models.Index(fields=["stand_in", "state"], name="od_req_assignment_stand_in"),
        ]


class Decision(OdModel):
    """What somebody decided. Never changed and never deleted on its own (guard G5), and without foreign keys, so that
    nothing that happens to a person or a request reaches it."""

    class Kind(models.TextChoices):
        APPROVE = "approve"
        REJECT = "reject"
        SEND_BACK = "send_back"

    request_id = models.UUIDField()
    step_id = models.UUIDField()
    assignment_id = models.UUIDField(unique=True)
    decided_by = models.UUIDField()
    on_behalf_of = models.UUIDField(null=True)
    decision = models.CharField(max_length=9, choices=Kind.choices)
    comment = models.TextField(blank=True, default="")
    # Other assignments of the step that this one decision closed.
    also_counts_for = models.JSONField(default=list)
    decided_at = models.DateTimeField(auto_now_add=True)

    objects = PartManager()

    class Meta:
        db_table = "od_req_decision"
        constraints = [
            models.CheckConstraint(condition=Q(decision="approve") | ~Q(comment=""), name="od_req_decision_says_why")
        ]
