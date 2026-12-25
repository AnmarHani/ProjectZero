# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.core.permissions import DEPARTMENT, FOLDER, PROJECT, TYPE
from projectzero.org.models.audience import Audience
from projectzero.org.models.base import OrgModel
from projectzero.org.models.department import Department
from projectzero.org.models.place import Folder
from projectzero.org.models.role import Role


class Grant(OrgModel):
    """An audience has a role in a place. Read only by `projectzero.org.access`, written by `projectzero.org.grants`."""

    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="grants")
    audience = models.ForeignKey(Audience, on_delete=models.PROTECT, related_name="grants")
    place_type = models.CharField(max_length=12)
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="grants")
    # Deleting a folder or a type revokes its grants first, each with its log entry.
    folder = models.ForeignKey(Folder, null=True, on_delete=models.CASCADE, related_name="grants")
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    # A request type. `projectzero.req` adds its types to the tree of places.
    type = models.ForeignKey("pz_req.RequestType", null=True, on_delete=models.CASCADE, related_name="+")
    created_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_org_grant"
        constraints = [
            models.CheckConstraint(
                condition=Q(place_type="organization", department=None, folder=None, project=None, type=None)
                | Q(place_type="department", department__isnull=False, folder=None, project=None, type=None)
                | Q(place_type="folder", department=None, folder__isnull=False, project=None, type=None)
                | Q(place_type="project", department=None, folder=None, project__isnull=False, type=None)
                | Q(place_type="type", department=None, folder=None, project=None, type__isnull=False),
                name="pz_org_grant_matches_place_type",
            )
        ]

    @property
    def place(self):
        return {self.place_type: self.department_id or self.folder_id or self.project_id or self.type_id or True}

    @staticmethod
    def columns(place):
        """What these columns hold for a place, to look a grant up or to write one."""
        [place_type] = place
        return {
            "place_type": place_type,
            "department_id": place.get(DEPARTMENT),
            "folder_id": place.get(FOLDER),
            "project_id": place.get(PROJECT),
            "type_id": place.get(TYPE),
        }


class ItemAccess(OrgModel):
    """Emergency access: one person may read one item for a limited time."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+", db_index=False)
    reason = models.TextField()
    granted_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "pz_org_item_access"
        indexes = [models.Index(fields=["user", "issue"], name="pz_org_item_access_user_issue")]
