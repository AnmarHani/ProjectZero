# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.core.models import PzModel


def empty_draft():
    return {"form": {"sections": []}, "chain": {"steps": []}}


class RequestType(PzModel):
    """What people can ask a department for. Its name is on the item type, its icon in Plane's row for that.

    The form, approval steps and targets have versions. Other settings apply at once. Who may send to it, read
    its requests and resolve them is said by roles on it, its folder and its department.
    """

    class State(models.TextChoices):
        DRAFT = "draft"
        PUBLISHED = "published"
        RETIRED = "retired"

    item_type = models.OneToOneField("pz_items.ItemType", on_delete=models.PROTECT, related_name="+")
    department = models.ForeignKey("pz_org.Department", on_delete=models.PROTECT, related_name="+")
    # Its place in the tree, written by `projectzero.org.placement`. The folder is one of its department.
    folder = models.ForeignKey("pz_org.Folder", null=True, on_delete=models.SET_NULL, related_name="+")
    sort_order = models.PositiveIntegerField(default=0)
    state = models.CharField(max_length=9, choices=State.choices, default=State.DRAFT)
    draft = models.JSONField(default=empty_draft)
    current_version = models.ForeignKey("TypeVersion", null=True, on_delete=models.PROTECT, related_name="+")
    admins_can_read = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_req_type"
        constraints = [
            models.CheckConstraint(
                condition=Q(state="draft", current_version=None)
                | (~Q(state="draft") & Q(current_version__isnull=False)),
                name="pz_req_type_draft_until_published",
            )
        ]


class TypeVersion(PzModel):
    """A form as it was published. Never changed (guard G5), because requests are read with the one they began with."""

    type = models.ForeignKey(RequestType, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    # {"form", "chain", "targets"}, with every text in both languages.
    definition = models.JSONField()
    # No foreign key: nothing that happens to the person may reach this row.
    published_by = models.UUIDField()
    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pz_req_type_version"
        constraints = [models.UniqueConstraint(fields=["type", "number"], name="pz_req_type_version_once")]


MOST_HELP_LINKS = 8


class HelpLink(PzModel):
    """An article that may answer the question before a request is sent. It applies at once, to every version,
    so that a link that moved is fixed for everybody."""

    type = models.ForeignKey(RequestType, on_delete=models.CASCADE, related_name="help_links")
    title_en = models.CharField(max_length=80, blank=True, default="")
    title_ar = models.CharField(max_length=80, blank=True, default="")
    url = models.CharField(max_length=500)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "pz_req_help_link"
        ordering = ["sort_order", "created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(title_en="", title_ar=""), name="pz_req_help_link_has_a_title"),
            models.CheckConstraint(condition=Q(url__startswith="https://"), name="pz_req_help_link_https"),
        ]
