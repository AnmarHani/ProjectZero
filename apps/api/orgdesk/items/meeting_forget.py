# SPDX-License-Identifier: AGPL-3.0-only

"""FR-33.29: one email address goes from the participants of every Meeting, with its name and answers.

    python manage.py od_meetings_forget lina@example.org

For a person who asks to be forgotten. Their entry leaves `people` of every Meeting, also of Meetings whose item was
deleted, and the audit log records how many Meetings changed, without the address (design 11.12 "Audit and notices").
Hosts are kept by name only, so they hold no address to remove.

A Meeting that still follows Calendly is read again when its booking changes there, and Calendly still has the
person: `still_in_calendly` says how many of the changed Meetings may get them back, so that they are removed there
too.
"""

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models.expressions import RawSQL
from django.utils import timezone

from orgdesk.core import audit
from orgdesk.items.meeting_models import Meeting

ACTION = "meetings.person_forgotten"

audit.register_action(ACTION, "instance", keys=("meetings",))

# The Meetings with a participant of this address, in any case of its letters.
_HOLDING = (
    "SELECT meeting.id FROM od_items_meeting AS meeting, jsonb_array_elements(meeting.people) AS person "
    "WHERE lower(person ->> 'email') = %s"
)


def address(given):
    """The address to look for, in small letters. ValueError when it is not an email address."""
    given = (given or "").strip()
    try:
        validate_email(given)
    except ValidationError:
        raise ValueError("not an email address") from None
    return given.lower()


def holding(given):
    """The Meetings that name the address."""
    return Meeting.objects.filter(id__in=RawSQL(_HOLDING, [address(given)]))


def forget(given):
    """Remove the address from every Meeting and record the count. Returns {meetings, still_in_calendly}."""
    wanted = address(given)
    now = timezone.now()
    changed = still_in_calendly = 0
    with transaction.atomic():
        rows = holding(wanted).select_for_update(of=("self",)).only("id", "people", "source_event", "ends_at")
        for row in rows.order_by("id"):
            people = [person for person in row.people if (person.get("email") or "").lower() != wanted]
            if len(people) == len(row.people):
                continue
            Meeting.objects.filter(id=row.id).update(people=people, updated_at=now)
            changed += 1
            still_in_calendly += bool(row.source_event and row.ends_at > now)
        audit.record(ACTION, actor=None, after={"meetings": changed})
    return {"meetings": changed, "still_in_calendly": still_in_calendly}
