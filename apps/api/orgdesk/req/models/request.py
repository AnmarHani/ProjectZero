# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.core.models import OdModel
from orgdesk.req.models.base import ScopedManager
from orgdesk.req.models.status import Status
from orgdesk.req.models.type import RequestType, TypeVersion


class RequestManager(ScopedManager):
    def visible_to(self, user_id):
        """Those that the person may open. Every address starts from here."""
        from orgdesk.req.visibility import predicate  # It needs this module first.

        return self._rows().filter(predicate(user_id))


def _person():
    return models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")


class Request(OdModel):
    """What a work item in the queue of a department is besides. The item has the title, `od_items_value` the answers.

    Written by `orgdesk.req.service` and nothing else.
    """

    id = None
    issue = models.OneToOneField("db.Issue", primary_key=True, on_delete=models.CASCADE, related_name="+")
    type = models.ForeignKey(RequestType, on_delete=models.PROTECT, related_name="+", db_index=False)
    # Of the form and the steps it was sent with. None while it is a draft.
    type_version = models.ForeignKey(TypeVersion, null=True, on_delete=models.PROTECT, related_name="+")
    department = models.ForeignKey("od_org.Department", on_delete=models.PROTECT, related_name="+", db_index=False)
    requester = _person()
    submitted_by = _person()
    status = models.ForeignKey(Status, on_delete=models.PROTECT, related_name="+")
    # Counts from the start again each time it is sent back and sent again.
    cycle = models.PositiveSmallIntegerField(default=1)
    # The switch of the type as it was when the request was sent. Turning it on opens no older request.
    admins_can_read = models.BooleanField(default=False)
    shared_with_admins_at = models.DateTimeField(null=True)
    shared_by = _person()
    # Made by the browser for one press of "Send request", so that pressing twice sends once.
    idempotency_key = models.CharField(max_length=64, null=True)
    submitted_at = models.DateTimeField(null=True)
    opened_at = models.DateTimeField(null=True)
    resolved_at = models.DateTimeField(null=True)
    closed_at = models.DateTimeField(null=True)
    reopened_from = models.ForeignKey("self", null=True, on_delete=models.SET_NULL, related_name="+")
    # No approver can be found for the current step.
    blocked = models.BooleanField(default=False)

    objects = RequestManager()

    class Meta:
        db_table = "od_req_request"
        constraints = [
            models.UniqueConstraint(fields=["submitted_by", "idempotency_key"], name="od_req_request_sent_once")
        ]
        indexes = [
            models.Index(fields=["department", "status"], name="od_req_request_queue"),
            models.Index(fields=["type", "opened_at"], name="od_req_request_open"),
        ]
