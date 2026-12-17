# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from orgdesk.core.permissions import DEPARTMENT, PROJECT
from orgdesk.org.models.audience import Audience
from orgdesk.org.models.base import OrgModel
from orgdesk.org.models.department import Department
from orgdesk.org.models.role import Role


class Grant(OrgModel):
    """An audience has a role in a place. Read only by `orgdesk.org.access`, written by `orgdesk.org.grants`."""

    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="grants")
    audience = models.ForeignKey(Audience, on_delete=models.PROTECT, related_name="grants")
    place_type = models.CharField(max_length=12)
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="grants")
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    created_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_org_grant"
        constraints = [
            models.CheckConstraint(
                condition=Q(place_type="organization", department=None, project=None)
                | Q(place_type="department", department__isnull=False, project=None)
                | Q(place_type="project", department=None, project__isnull=False),
                name="od_org_grant_matches_place_type",
            )
        ]

    @property
    def place(self):
        return {self.place_type: self.department_id or self.project_id or True}

    @staticmethod
    def columns(place):
        """What these columns hold for a place, to look a grant up or to write one."""
        [place_type] = place
        return {"place_type": place_type, "department_id": place.get(DEPARTMENT), "project_id": place.get(PROJECT)}


class ItemAccess(OrgModel):
    """Emergency access: one person may read one item for a limited time."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+", db_index=False)
    reason = models.TextField()
    granted_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "od_org_item_access"
        indexes = [models.Index(fields=["user", "issue"], name="od_org_item_access_user_issue")]
