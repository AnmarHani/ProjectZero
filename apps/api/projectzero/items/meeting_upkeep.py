# SPDX-License-Identifier: AGPL-3.0-only

"""Every 15 minutes: Plane's dates follow each Meeting, and what is no longer needed about its people goes.

Beat queues the job `meetings.tick`; at most one waits at a time. Its handler does the upkeep below also when Calendly
is not connected, then reads Calendly when it is (`calendly/reading.py`). Every step can be repeated without harm, and
nothing about a participant is logged, kept in the job or recorded in the audit log.

- Plane's start date and due date are the first and the last day of the Meeting, in the organization's time
  zone. A date that somebody changed by hand is put back.
- A Meeting whose item was deleted, or is gone, loses its people, place and join link. A row made by hand is
  then deleted; one that follows Calendly is kept until it has ended, so that a reading does not create it again.
- The answers of participants go 30 days after the Meeting ended; for a cancelled Meeting the people go
  30 days after it was cancelled. The Meeting itself stays, and `emptied` says what went.
"""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import F, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.models import OrgSettings
from projectzero.items.calendly import reading
from projectzero.items.meeting_models import Meeting, MeetingFollowUp
from plane.db.models import Issue

KIND = "meetings.tick"
KEEP = timedelta(days=30)
BATCH = 500


def queue():
    """Queue the upkeep unless one already waits."""
    return jobs.enqueue(KIND, {}, dedupe_key=KIND)


@jobs.handler(KIND)
def tick(payload):
    upkeep()
    reading.read()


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
    """Repair up to one batch of mismatches without changing item history."""
    zone = ZoneInfo(OrgSettings.get().timezone)
    rows = (
        Meeting.objects.filter(issue__isnull=False, issue__deleted_at=None)
        .annotate(
            first_day=TruncDate("starts_at", tzinfo=zone),
            # A booking that ends at midnight belongs to the previous day.
            last_day=TruncDate(F("ends_at") - timedelta(microseconds=1), tzinfo=zone),
        )
        .exclude(issue__start_date=F("first_day"), issue__target_date=F("last_day"))
        .values_list("issue_id", "first_day", "last_day", "issue__start_date", "issue__target_date")
        .order_by("id")[:BATCH]
    )
    changed = 0
    for issue_id, first, last, start_date, target_date in rows:
        # Leave a concurrent edit alone. The next pass will see the new dates.
        changed += Issue.all_objects.filter(
            id=issue_id, deleted_at=None, start_date=start_date, target_date=target_date
        ).update(start_date=first, target_date=last)
    return changed


def forget_deleted(now):
    """Returns how many rows were emptied or deleted."""
    gone = Meeting.objects.filter(
        Q(is_personal=False, issue__isnull=True) | Q(issue__deleted_at__isnull=False) | Q(is_personal=True, owner=None)
    )
    changed = 0
    with transaction.atomic():
        # A booking that is still to come would be read again from Calendly.
        kept = gone.exclude(source_event=None).filter(ends_at__gt=now)
        empty = {
            "title": "",
            "people": [],
            "hosts": [],
            "more_people": 0,
            "place": "",
            "place_kind": "",
            "join_url": "",
            "join_state": "",
            "cancel_reason": "",
            "emptied": Meeting.Emptied.PEOPLE,
            "notes": {},
        }
        changed += kept.exclude(**empty).update(**empty, updated_at=now)
        MeetingFollowUp.objects.filter(meeting__in=kept).delete()
        gone = gone.exclude(id__in=kept.values("id"))
        changed += gone.delete()[1].get(Meeting._meta.label, 0)
    return changed


def forget_people(now):
    """Its names, addresses and answers, 30 days after the cancellation."""
    empty = {"people": [], "more_people": 0, "cancel_reason": "", "emptied": Meeting.Emptied.PEOPLE}
    rows = Meeting.objects.filter(cancelled_at__lte=now - KEEP).exclude(**empty)
    return rows.update(**empty, updated_at=now)


def forget_answers(now):
    """The answers of participants, 30 days after the Meeting ended."""
    rows = Meeting.objects.filter(ends_at__lte=now - KEEP, emptied="")
    changed = 0
    with transaction.atomic():
        for row in rows.select_for_update(skip_locked=True).only("id", "people").iterator(BATCH):
            people = [{key: value for key, value in person.items() if key != "answers"} for person in row.people]
            changed += Meeting.objects.filter(id=row.id, emptied="").update(
                people=people, emptied=Meeting.Emptied.ANSWERS, updated_at=now
            )
    return changed
