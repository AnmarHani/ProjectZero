# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import F, Q

from projectzero.core.models import PzModel


class Meeting(PzModel):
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
    issue = models.OneToOneField("db.Issue", null=True, on_delete=models.SET_NULL, related_name="pz_meeting")
    # A missing project item is a deletion tombstone. Only an explicitly personal meeting may stand alone.
    is_personal = models.BooleanField(default=False)
    owner = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    title = models.CharField(max_length=255, blank=True, default="")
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
    # The booking in Calendly, for a Meeting that the reading made. One Meeting per booking,
    # also after its item was deleted, so that it is not made again.
    source_event = models.CharField(max_length=300, null=True, unique=True)
    source_type = models.CharField(max_length=300, blank=True, default="")
    # What Calendly said when its invitees were last read: they are read again only when one of these changed.
    source_updated_at = models.DateTimeField(null=True)
    source_people = models.PositiveIntegerField(default=0)
    # Whether the host marked the invitees as no-shows in Calendly, read after the Meeting ended. Never who.
    no_show = models.CharField(max_length=4, choices=NoShow.choices, blank=True, default="")
    no_show_read_at = models.DateTimeField(null=True)
    # Local writing. Calendar imports own the booking details and leave this column alone.
    notes = models.JSONField(default=dict)

    class Meta:
        db_table = "pz_items_meeting"
        constraints = [
            models.CheckConstraint(condition=Q(is_personal=False) | Q(issue=None), name="pz_meeting_personal_no_issue"),
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="pz_items_meeting_ends_later"),
        ]
        indexes = [models.Index(fields=["starts_at"], name="pz_items_meeting_by_start")]


class MeetingFollowUp(PzModel):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="follow_ups")
    action_id = models.UUIDField()
    # Keep the conversion recorded even if the task is removed.
    issue_id = models.UUIDField()

    class Meta:
        db_table = "pz_items_meeting_follow_up"
        constraints = [
            models.UniqueConstraint(fields=["meeting", "action_id"], name="pz_meeting_follow_up_once"),
        ]


class CalendarShare(PzModel):
    """Read access to one person's appointments. No access to a shared calendar is passed along."""

    owner = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    viewer = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_items_calendar_share"
        constraints = [
            models.UniqueConstraint(fields=["owner", "viewer"], name="pz_calendar_share_once"),
            models.CheckConstraint(condition=~Q(owner=F("viewer")), name="pz_calendar_not_self"),
        ]


class PersonalCalendly(PzModel):
    """One verified Calendly identity per person, with an encrypted credential."""

    user = models.OneToOneField("db.User", on_delete=models.CASCADE, related_name="+")
    uri = models.CharField(max_length=300, unique=True)
    account = models.CharField(max_length=255, blank=True, default="")
    token = models.TextField()
    state = models.CharField(max_length=16, default="pending")
    last_ok_at = models.DateTimeField(null=True)
    last_try_at = models.DateTimeField(null=True)
    problem = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        db_table = "pz_items_personal_calendly"


class MeetingQuestion(PzModel):
    """What one assignee answered when asked whether an ended Meeting is done: "Later" or "Keep open".

    "Done" and "Didn't happen" are Plane's own change of the item's status, so they leave no row here.
    """

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="questions")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    # Asked again from then on.
    ask_after = models.DateTimeField(null=True)
    # Not asked again.
    stopped = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_meeting_question"
        constraints = [models.UniqueConstraint(fields=["meeting", "user"], name="pz_items_meeting_question_once")]
