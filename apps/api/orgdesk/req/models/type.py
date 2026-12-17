# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from orgdesk.core.models import OdModel


def empty_draft():
    return {"form": {"sections": []}, "chain": {"steps": []}}


def _people(related_name):
    return models.ForeignKey("od_org.Audience", null=True, on_delete=models.PROTECT, related_name=related_name)


class RequestType(OdModel):
    """What people can ask a department for. Its name is on the item type, its icon in Plane's row for that.

    Only the form and the approval steps have versions. Everything else here applies at once.
    """

    class State(models.TextChoices):
        DRAFT = "draft"
        PUBLISHED = "published"
        RETIRED = "retired"

    item_type = models.OneToOneField("od_items.ItemType", on_delete=models.PROTECT, related_name="+")
    department = models.ForeignKey("od_org.Department", on_delete=models.PROTECT, related_name="+")
    # Its place in the tree, written by `orgdesk.org.placement`. The folder is one of its department.
    folder = models.ForeignKey("od_org.Folder", null=True, on_delete=models.SET_NULL, related_name="+")
    sort_order = models.PositiveIntegerField(default=0)
    state = models.CharField(max_length=9, choices=State.choices, default=State.DRAFT)
    draft = models.JSONField(default=empty_draft)
    current_version = models.ForeignKey("TypeVersion", null=True, on_delete=models.PROTECT, related_name="+")
    # None is nobody.
    requester_audience = _people("requesters_of")
    resolver_audience = _people("resolvers_of")
    viewer_audience = _people("viewers_of")
    admins_can_read = models.BooleanField(default=False)

    class Meta:
        db_table = "od_req_type"
        constraints = [
            models.CheckConstraint(
                condition=Q(state="draft", current_version=None)
                | (~Q(state="draft") & Q(current_version__isnull=False)),
                name="od_req_type_draft_until_published",
            )
        ]


class TypeVersion(OdModel):
    """A form as it was published. Never changed (guard G5), because requests are read with the one they began with."""

    type = models.ForeignKey(RequestType, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    # {"form", "chain", "targets"}, with every text in both languages.
    definition = models.JSONField()
    # No foreign key: nothing that happens to the person may reach this row.
    published_by = models.UUIDField()
    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "od_req_type_version"
        constraints = [models.UniqueConstraint(fields=["type", "number"], name="od_req_type_version_once")]
