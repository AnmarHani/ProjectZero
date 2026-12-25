# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Exists, OuterRef, Q

from projectzero.core.models import PzModel
from projectzero.req.models.base import ScopedManager
from projectzero.req.models.request import Request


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

    def stood_in(self):
        """Where somebody else may decide, or has. A stand-in who has not decided is out as soon as nobody waits."""
        theirs = Decision.objects._rows().filter(assignment_id=OuterRef("pk"), decided_by=OuterRef("stand_in"))
        waits = Q(state=Assignment.State.WAITING)
        return self._rows().filter(waits | Exists(theirs), stand_in__isnull=False, step__activated_at__isnull=False)

    def turn_of(self, user_id):
        """Where this person was asked, for themselves or for somebody on leave."""
        return self._rows().filter(Q(approver=user_id) | Q(stand_in=user_id), step__activated_at__isnull=False)


class StepManager(PartManager):
    def approved(self, request):
        """The steps that people approved since it was last sent. There can be none, when conditions skip them all."""
        return self.of(request).filter(cycle=request.cycle, state=Step.State.COMPLETE)


class Step(PzModel):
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
    reminded_at = models.DateTimeField(null=True)
    late_notified_at = models.DateTimeField(null=True)
    handed_over_at = models.DateTimeField(null=True)
    # Nobody can decide at it. If that is still so then, its department hears of it.
    blocked_notice_at = models.DateTimeField(null=True)

    objects = StepManager()

    class Meta:
        db_table = "pz_req_step"
        constraints = [models.UniqueConstraint(fields=["request", "cycle", "number"], name="pz_req_step_once")]


class Assignment(PzModel):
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
    # Whoever decides meanwhile, see `projectzero.req.standins`. It stays when the step is over.
    stand_in = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)
    state = models.CharField(max_length=10, choices=State.choices, default=State.UPCOMING)

    objects = AssignmentManager()

    class Meta:
        db_table = "pz_req_assignment"
        constraints = [models.UniqueConstraint(fields=["step", "approver"], name="pz_req_assignment_once")]
        indexes = [
            models.Index(fields=["approver", "state"], name="pz_req_assignment_approver"),
            models.Index(fields=["stand_in", "state"], name="pz_req_assignment_stand_in"),
        ]


class Decision(PzModel):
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
        db_table = "pz_req_decision"
        constraints = [
            models.CheckConstraint(condition=Q(decision="approve") | ~Q(comment=""), name="pz_req_decision_says_why")
        ]
