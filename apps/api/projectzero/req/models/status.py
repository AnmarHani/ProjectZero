# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.items.field_models import Named


class Status(Named):
    """What a department calls one step in the life of a request. Every department has the ten standard ones."""

    class Standard(models.TextChoices):
        DRAFT = "draft"
        WAITING_FOR_APPROVAL = "waiting_for_approval"
        CHANGES_REQUESTED = "changes_requested"
        OPEN = "open"
        IN_PROGRESS = "in_progress"
        WAITING_FOR_REQUESTER = "waiting_for_requester"
        RESOLVED = "resolved"
        CLOSED = "closed"
        REJECTED = "rejected"
        CANCELLED = "cancelled"

    department = models.ForeignKey("pz_org.Department", on_delete=models.CASCADE, related_name="+")
    # What the status means to the rules. A department may have several for one standard, only one is the system's.
    standard = models.CharField(max_length=21, choices=Standard.choices)
    # The same step in Plane, so that filters, boards and `completed_at` work as for tasks.
    state = models.OneToOneField("db.State", on_delete=models.PROTECT, related_name="+")
    is_system = models.BooleanField(default=False)
    position = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "pz_req_status"
        constraints = [
            models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_req_status_has_a_name"),
            models.UniqueConstraint(
                fields=["department", "standard"], condition=Q(is_system=True), name="pz_req_status_one_of_the_system"
            ),
        ]
