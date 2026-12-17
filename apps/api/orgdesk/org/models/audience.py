# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from orgdesk.org.models.base import OrgModel
from orgdesk.org.models.department import Department
from orgdesk.org.models.group import Group


class Audience(OrgModel):
    """Made by `orgdesk.org.audience.make` and never changed, because several places may share it."""

    class Meta:
        db_table = "od_org_audience"


class AudienceEntry(OrgModel):
    class Kind(models.TextChoices):
        EVERYONE = "everyone"
        PERSON = "person"
        GROUP = "group"
        DEPARTMENT = "department"

    audience = models.ForeignKey(Audience, on_delete=models.CASCADE, related_name="entries")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    user = models.ForeignKey("db.User", null=True, on_delete=models.CASCADE, related_name="+")
    group = models.ForeignKey(Group, null=True, on_delete=models.PROTECT, related_name="audience_entries")
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="audience_entries")

    class Meta:
        db_table = "od_org_audience_entry"
        constraints = [
            models.CheckConstraint(
                condition=Q(kind="everyone", user=None, group=None, department=None)
                | Q(kind="person", user__isnull=False, group=None, department=None)
                | Q(kind="group", user=None, group__isnull=False, department=None)
                | Q(kind="department", user=None, group=None, department__isnull=False),
                name="od_org_audience_entry_matches_kind",
            ),
            models.UniqueConstraint(
                fields=["audience", "user", "group", "department"],
                name="od_org_audience_entry_once",
                nulls_distinct=False,
            ),
        ]
