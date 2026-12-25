# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import F, Q

from projectzero.org.models.base import OrgModel


class Leave(OrgModel):
    """Days on which somebody is away, both ends included. What is over stays: whoever counts working hours needs it."""

    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+", db_index=False)
    starts_on = models.DateField()
    ends_on = models.DateField()
    # Decides in their place meanwhile. Without one it is their manager, see `projectzero.req.standins`.
    stand_in = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    set_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)

    class Meta:
        db_table = "pz_org_leave"
        constraints = [
            models.CheckConstraint(condition=Q(ends_on__gte=F("starts_on")), name="pz_org_leave_in_order"),
            models.CheckConstraint(condition=~Q(stand_in=F("user")), name="pz_org_leave_not_own_stand_in"),
        ]
        indexes = [
            models.Index(fields=["user", "ends_on"], name="pz_org_leave_user"),
            models.Index(fields=["ends_on"], name="pz_org_leave_ends"),
        ]
