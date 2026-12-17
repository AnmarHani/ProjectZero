# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.org.models.base import NamedModel, OrgModel


class Group(NamedModel):
    class Meta(NamedModel.Meta):
        db_table = "od_org_group"


class GroupMember(OrgModel):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "od_org_group_member"
        constraints = [models.UniqueConstraint(fields=["group", "user"], name="od_org_group_member_once")]
