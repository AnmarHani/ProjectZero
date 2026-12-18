# SPDX-License-Identifier: AGPL-3.0-only

"""Every 15 minutes: Plane's dates follow each Meeting, and what is no longer needed about its people goes
(design 11.12 "Upkeep", TK-231).

Beat queues the job `meetings.tick`; at most one waits at a time. Its handler does the upkeep below also when Calendly
is not connected. Reading Calendly joins the same job (TK-236). Every step can be repeated without harm, and nothing
about a participant is logged, kept in the job or recorded in the audit log.

- FR-33.5: Plane's start date and due date are the first and the last day of the Meeting, in the organization's time
  zone. A date that somebody changed by hand is put back.
- FR-33.27: a Meeting whose item was deleted, or is gone, loses its people, place and join link. A row made by hand is
  then deleted; one that follows Calendly is kept until it has ended, so that a reading does not create it again.
- FR-33.26: the answers of participants go 30 days after the Meeting ended; for a cancelled Meeting the people go
  30 days after it was cancelled. The Meeting itself stays, and `emptied` says what went.
"""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from orgdesk.core import jobs
from orgdesk.core.models import OrgSettings
from orgdesk.items.meeting_models import Meeting
from plane.db.models import Issue

KIND = "meetings.tick"
KEEP = timedelta(days=30)
BATCH = 500
# Added by the Calendly reading (design 11.12): a row with it follows a booking.
SOURCE = "source_event"


def queue():
    """Queue the upkeep unless one already waits."""
    return jobs.enqueue(KIND, {}, dedupe_key=KIND)


@jobs.handler(KIND)
def tick(payload):
    upkeep()


def upkeep(now=None):
    """Do every step once. Returns how many Meetings each step changed."""
    now = now or timezone.now()
    return {
        "dates": follow_dates(),
        "deleted": forget_deleted(now),
        "people": forget_people(now),
        "answers": forget_answers(now),
    }


def follow_dates():
    """FR-33.5. Plane's two dates of every Meeting whose item exists, set where they differ."""
    zone = ZoneInfo(OrgSettings.get().timezone)
    rows = (
        Meeting.objects.filter(issue__isnull=False, issue__deleted_at=None)
        .values_list("issue_id", "starts_at", "ends_at", "issue__start_date", "issue__target_date")
        .order_by("id")
    )
    wrong = {}
    for issue_id, starts_at, ends_at, start_date, target_date in rows.iterator(chunk_size=BATCH):
        first, last = _days(starts_at, ends_at, zone)
        if (start_date, target_date) != (first, last):
            wrong[issue_id] = (first, last)
    changed = 0
    for issue_id, (first, last) in wrong.items():
        # A queryset update: no history line, no notice and no new `updated_at`, as for any work of the server.
        changed += Issue.all_objects.filter(id=issue_id).update(start_date=first, target_date=last)
    return changed


def forget_deleted(now):
    """FR-33.27. Returns how many rows were emptied or deleted."""
    gone = Meeting.objects.filter(Q(issue__isnull=True) | Q(issue__deleted_at__isnull=False))
    changed = 0
    with transaction.atomic():
        if _follows_calendly():
            kept = gone.exclude(**{f"{SOURCE}__isnull": True}).filter(ends_at__gt=now)
            changed += _empty(kept.exclude(people=[], place="", join_url="", more_people=0))
            gone = gone.exclude(id__in=kept.values("id"))
        changed += gone.delete()[1].get(Meeting._meta.label, 0)
    return changed


def forget_people(now):
    """FR-33.26, a cancelled Meeting: its names, addresses and answers, 30 days after the cancellation."""
    rows = Meeting.objects.filter(cancelled_at__lte=now - KEEP).exclude(emptied=Meeting.Emptied.PEOPLE)
    return rows.update(people=[], more_people=0, emptied=Meeting.Emptied.PEOPLE, updated_at=now)


def forget_answers(now):
    """FR-33.26: the answers of participants, 30 days after the Meeting ended."""
    rows = Meeting.objects.filter(ends_at__lte=now - KEEP, emptied="")
    changed = 0
    with transaction.atomic():
        for row in rows.select_for_update(skip_locked=True).only("id", "people").iterator(BATCH):
            people = [{key: value for key, value in person.items() if key != "answers"} for person in row.people]
            changed += Meeting.objects.filter(id=row.id, emptied="").update(
                people=people, emptied=Meeting.Emptied.ANSWERS, updated_at=now
            )
    return changed


def _empty(rows):
    return rows.update(people=[], more_people=0, place="", place_kind="", join_url="", updated_at=timezone.now())


def _days(starts_at, ends_at, zone):
    """As `meetings.days`, with the zone read once for all rows."""
    last = ends_at - timedelta(microseconds=1)
    return starts_at.astimezone(zone).date(), last.astimezone(zone).date()


def _follows_calendly():
    return any(field.name == SOURCE for field in Meeting._meta.get_fields())
