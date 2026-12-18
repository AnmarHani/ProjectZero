# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import F, Q

from orgdesk.core.models import OdModel


class Meeting(OdModel):
    """What a work item of the type Meeting has besides Plane's columns.

    It names people from outside, who may be shown only to those who can open the item: see `meetings.read_for`.
    """

    class PlaceKind(models.TextChoices):
        PHYSICAL = "physical"
        ONLINE = "online"
        PHONE = "phone"
        OTHER = "other"

    class CancelledBy(models.TextChoices):
        HOST = "host"
        INVITEE = "invitee"

    class Emptied(models.TextChoices):
        ANSWERS = "answers"
        PEOPLE = "people"

    class JoinState(models.TextChoices):
        PENDING = "pending"
        FAILED = "failed"

    class NoShow(models.TextChoices):
        SOME = "some"
        ALL = "all"

    # Empty once the item is deleted.
    issue = models.OneToOneField("db.Issue", null=True, on_delete=models.SET_NULL, related_name="od_meeting")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    place_kind = models.CharField(max_length=8, choices=PlaceKind.choices, blank=True, default="")
    place = models.CharField(max_length=300, blank=True, default="")
    join_url = models.CharField(max_length=2000, blank=True, default="")
    # Calendly's conference link is made after the booking: not there yet, or it could not be made.
    join_state = models.CharField(max_length=7, choices=JoinState.choices, blank=True, default="")
    # [{"name": "Huda", "user_id": null}]
    hosts = models.JSONField(default=list)
    # [{"kind": "invitee" or "guest", "name": "Lina", "email": "lina@example.org", "user_id": null,
    #   "answers": [{"question": "Topic", "answer": "Prices"}]}]
    people = models.JSONField(default=list)
    # How many are left out of `people`.
    more_people = models.PositiveIntegerField(default=0)
    cancelled_at = models.DateTimeField(null=True)
    cancelled_by = models.CharField(max_length=7, choices=CancelledBy.choices, blank=True, default="")
    cancel_reason = models.CharField(max_length=1000, blank=True, default="")
    moved_at = models.DateTimeField(null=True)
    moved_from = models.DateTimeField(null=True)
    # What was removed because it was old.
    emptied = models.CharField(max_length=7, choices=Emptied.choices, blank=True, default="")
    # The booking in Calendly, for a Meeting that the reading made (design 11.12). One Meeting per booking (FR-33.20),
    # also after its item was deleted, so that it is not made again (FR-33.19).
    source_event = models.CharField(max_length=300, null=True, unique=True)
    source_type = models.CharField(max_length=300, blank=True, default="")
    # What Calendly said when its invitees were last read: they are read again only when one of these changed.
    source_updated_at = models.DateTimeField(null=True)
    source_people = models.PositiveIntegerField(default=0)
    # Whether the host marked the invitees as no-shows in Calendly, read after the Meeting ended (FR-33.33). Never who.
    no_show = models.CharField(max_length=4, choices=NoShow.choices, blank=True, default="")
    no_show_read_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_items_meeting"
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="od_items_meeting_ends_later")
        ]
        indexes = [models.Index(fields=["starts_at"], name="od_items_meeting_by_start")]


class MeetingQuestion(OdModel):
    """What one assignee answered when asked whether an ended Meeting is done (FR-33.30): "Later" or "Keep open".

    "Done" and "Didn't happen" are Plane's own change of the item's status, so they leave no row here.
    """

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="questions")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    # Asked again from then on.
    ask_after = models.DateTimeField(null=True)
    # Not asked again.
    stopped = models.BooleanField(default=False)

    class Meta:
        db_table = "od_items_meeting_question"
        constraints = [models.UniqueConstraint(fields=["meeting", "user"], name="od_items_meeting_question_once")]
