# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.org.models.base import OrgModel
from projectzero.org.models.department import Department
from projectzero.org.models.team import Team


class Audience(OrgModel):
    """Made by `projectzero.org.audience.make` and never changed, because several places may share it."""

    class Meta:
        db_table = "pz_org_audience"


class AudienceEntry(OrgModel):
    class Kind(models.TextChoices):
        EVERYONE = "everyone"
        PERSON = "person"
        TEAM = "team"
        DEPARTMENT = "department"

    audience = models.ForeignKey(Audience, on_delete=models.CASCADE, related_name="entries")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    user = models.ForeignKey("db.User", null=True, on_delete=models.CASCADE, related_name="+")
    team = models.ForeignKey(Team, null=True, on_delete=models.PROTECT, related_name="audience_entries")
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="audience_entries")

    class Meta:
        db_table = "pz_org_audience_entry"
        constraints = [
            models.CheckConstraint(
                condition=Q(kind="everyone", user=None, team=None, department=None)
                | Q(kind="person", user__isnull=False, team=None, department=None)
                | Q(kind="team", user=None, team__isnull=False, department=None)
                | Q(kind="department", user=None, team=None, department__isnull=False),
                name="pz_org_audience_entry_matches_kind",
            ),
            models.UniqueConstraint(
                fields=["audience", "user", "team", "department"],
                name="pz_org_audience_entry_once",
                nulls_distinct=False,
            ),
        ]
