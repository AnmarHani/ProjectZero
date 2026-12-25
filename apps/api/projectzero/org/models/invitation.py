# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.org.models.base import OrgModel


class Invitation(OrgModel):
    """What Plane's row does not say about an invitation. The row has the address, and whether it was accepted."""

    id = None
    invite = models.OneToOneField(
        "db.WorkspaceMemberInvite", primary_key=True, on_delete=models.CASCADE, related_name="pz_invitation"
    )
    # Of the link that is shown to the inviter once.
    token_hash = models.CharField(max_length=64)
    # Of the link in the email. It is a new one at each attempt to send it, so the inviter's must be another.
    mailed_hash = models.CharField(max_length=64, blank=True, default="")
    expires_at = models.DateTimeField()
    # IDs only: manager, teams[], departments[], grants[] with role and place, and the locale.
    preset = models.JSONField(default=dict)
    invited_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "pz_org_invitation"
