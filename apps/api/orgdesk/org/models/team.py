# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.org.models.base import NamedModel, OrgModel
from orgdesk.org.models.department import Department


class Team(NamedModel):
    # None for a team of the organization. Members may come from anywhere.
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="teams")

    class Meta(NamedModel.Meta):
        db_table = "od_org_team"


class TeamMember(OrgModel):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    # Chooses who else is in it. A team may have several leads, or none.
    is_lead = models.BooleanField(default=False)

    class Meta:
        db_table = "od_org_team_member"
        constraints = [models.UniqueConstraint(fields=["team", "user"], name="od_org_team_member_once")]
