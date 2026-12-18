# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from orgdesk.org.models.base import NamedModel, OrgModel
from orgdesk.org.models.department import Department


class Team(NamedModel):
    # None for a team of the organization. Members may come from anywhere.
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="teams")
    # Whether a signed-in person may ask to join it (FR-03.16). On for a new team of a department, off for one of the
    # organization: `teams.create` decides.
    can_ask = models.BooleanField(default=False)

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


class TeamLink(OrgModel):
    """The invite link of a team (FR-03.13). Only the hash of its secret is kept, so nothing can show it twice. A team
    has at most one link that has not ended."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="links")
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    expires_at = models.DateTimeField()
    # When somebody ended it or made a new one. It stays, for the requests that came through it.
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_org_team_link"
        constraints = [
            models.UniqueConstraint(fields=["team"], condition=Q(revoked_at=None), name="od_org_team_link_one_live")
        ]


class TeamJoin(OrgModel):
    """Somebody who asked to join a team, through its link or from inside (FR-03.14, FR-03.16). A person without an
    account is known by the address and the name that their sign-in provider gave."""

    LINK, ASK = "link", "ask"
    WAITING, APPROVED, DECLINED = "waiting", "approved", "declined"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="joins")
    user = models.ForeignKey("db.User", null=True, on_delete=models.CASCADE, related_name="+")
    email = models.CharField(max_length=255, blank=True, default="")
    display_name = models.CharField(max_length=255, blank=True, default="")
    via = models.CharField(max_length=4, choices=[(LINK, "Link"), (ASK, "Ask")])
    state = models.CharField(
        max_length=8, choices=[(WAITING, "Waiting"), (APPROVED, "Approved"), (DECLINED, "Declined")], default=WAITING
    )
    decided_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_org_team_join"
        constraints = [
            models.CheckConstraint(
                condition=Q(user__isnull=False, email="") | Q(user=None) & ~Q(email=""),
                name="od_org_team_join_person_or_address",
            ),
            models.UniqueConstraint(
                fields=["team", "user"], condition=Q(state="waiting", user__isnull=False), name="od_org_team_join_once"
            ),
            models.UniqueConstraint(
                fields=["team", "email"], condition=Q(state="waiting", user=None), name="od_org_team_join_address_once"
            ),
        ]
