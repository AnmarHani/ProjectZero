# SPDX-License-Identifier: AGPL-3.0-only

"""Meetings: work items with a time, a place and participants (FR-33).

Names, addresses and answers of participants are shown by `read_for` alone. They never go into a log, a notice, a job
or Plane's tables.
"""

from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.db.models import F
from django.db.models.functions import Lower

from orgdesk.core import i18n
from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items.field_models import ItemType
from orgdesk.items.meeting_models import Meeting
from orgdesk.org import access, people
from orgdesk.org.workspace import the_workspace
from plane.db.models import IssueType

KEY = "meeting"

MAX_PEOPLE = 50
MAX_DAYS = 7


def meeting_type():
    """The one type Meeting, with its row in Plane's table. Made when it is first needed, because the workspace does not
    exist yet when migrations run."""
    types = ItemType.objects.filter(key=KEY)
    if found := types.first():
        return found
    name_en, name_ar = (i18n.t("meetings.type", locale) for locale in ("en", "ar"))
    try:
        with transaction.atomic():
            issue_type = IssueType.objects.create(workspace=the_workspace(), name=name_en)
            return ItemType.objects.create(
                key=KEY, category="task", issue_type=issue_type, name_en=name_en, name_ar=name_ar
            )
    except IntegrityError:
        # Somebody else made it at the same moment. Our row in Plane's table went with the rollback.
        return types.get()


def days(starts_at, ends_at):
    """The first and the last day in the organization's time zone."""
    zone = ZoneInfo(OrgSettings.get().timezone)
    # One that ends at midnight does not take place on the day that begins then.
    last = ends_at - timedelta(microseconds=1)
    return starts_at.astimezone(zone).date(), last.astimezone(zone).date()


def match(emails):
    """{address in lower case: ID of the active account that has it}. By the whole address and never by a name."""
    accounts = people.active().annotate(address=Lower("email"))
    return dict(accounts.filter(address__in={email.lower() for email in emails}).values_list("address", "id"))


def read_for(user_id, issue_ids):
    """{item ID: Meeting} for those of the items in a project that the person may read. Any other item is missing,
    whatever the reason. So is a request, which has its own addresses, and an item that was opened by emergency access:
    `org/views/item_view.py` alone shows that one, and records that it did."""
    projects, _ = access.readable(user_id)
    rows = Meeting.objects.filter(issue__in=issue_ids, issue__project__in=projects, issue__deleted_at=None)
    writable = {place[PROJECT] for place in access.places_with(user_id, PROJECT_ITEMS_WRITE) if PROJECT in place}
    rows = rows.annotate(project_id=F("issue__project"))
    return {row.issue_id: shape(row, row.project_id in writable) for row in rows}


def shape(row, can_edit):
    """As the web gets it."""
    return {
        "item_id": row.issue_id,
        "starts_at": _utc(row.starts_at),
        "ends_at": _utc(row.ends_at),
        "place_kind": row.place_kind,
        "place": row.place,
        "join_url": row.join_url,
        "hosts": row.hosts,
        "people": row.people,
        "more_people": row.more_people,
        "moved": {"at": _utc(row.moved_at), "from": _utc(row.moved_from)} if row.moved_at else None,
        "cancelled": {"at": _utc(row.cancelled_at), "by": row.cancelled_by, "reason": row.cancel_reason}
        if row.cancelled_at
        else None,
        "emptied": row.emptied,
        "can_edit": can_edit,
    }


def _utc(moment):
    return moment and moment.astimezone(UTC)


def in_use(user_id):
    """Whether a project that the person can read has a Meeting."""
    projects, _ = access.readable(user_id)
    return Meeting.objects.filter(issue__project__in=projects, issue__deleted_at=None).exists()
