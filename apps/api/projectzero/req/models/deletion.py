# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.core.models import PzModel
from projectzero.req.models.approval import PartManager
from projectzero.req.models.request import Request


class Deletion(PzModel):
    """An org admin asks to delete the request for good. It goes with the request, or when a manager keeps that."""

    request = models.OneToOneField(Request, on_delete=models.CASCADE, related_name="+")
    asked_by = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    reason = models.TextField()

    objects = PartManager()

    class Meta:
        db_table = "pz_req_deletion"


class Purge(PzModel):
    """A manager asks to delete the ended requests of the department for good. Another manager or an org admin agrees,
    and then a job deletes them and this row together."""

    department = models.OneToOneField("pz_org.Department", on_delete=models.CASCADE, related_name="+")
    # The requests that ended before this day, in the organization's time zone.
    before = models.DateField()
    asked_by = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    agreed_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "pz_req_purge"
