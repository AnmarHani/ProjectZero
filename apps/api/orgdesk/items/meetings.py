# SPDX-License-Identifier: AGPL-3.0-only

"""Meetings: work items with a time, a place and participants (FR-33).

Names, addresses and answers of participants are shown by `read_for` alone. They never go into a log, a notice, a job
or Plane's tables.
"""

from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F
from django.db.models.functions import Lower
from django.utils import timezone

from orgdesk.core import i18n
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items import fields
from orgdesk.items.calendly import connection, links
from orgdesk.items.field_models import ItemType
from orgdesk.items.meeting_models import Meeting
from orgdesk.org import access, people
from orgdesk.org.workspace import the_workspace
from plane.db.models import Issue, IssueType

KEY = "meeting"

MAX_PEOPLE = 50
MAX_DAYS = 7
# As the columns of `Meeting` and the address of an account.
LONGEST_PLACE = 300
LONGEST_NAME = 200
LONGEST_EMAIL = 254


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
    followed = calendly_types()
    return {row.issue_id: shape(row, row.project_id in writable, followed) for row in rows}


def shape(row, can_edit, followed=None):
    """As the web gets it. `followed` is what `calendly_types` gives, for many rows at once."""
    followed = calendly_types() if followed is None else followed
    return {
        "item_id": row.issue_id,
        "starts_at": _utc(row.starts_at),
        "ends_at": _utc(row.ends_at),
        "place_kind": row.place_kind,
        "place": row.place,
        "join_url": row.join_url,
        "join_state": row.join_state,
        "hosts": row.hosts,
        "people": row.people,
        "more_people": row.more_people,
        "moved": {"at": _utc(row.moved_at), "from": _utc(row.moved_from)} if row.moved_at else None,
        "cancelled": {"at": _utc(row.cancelled_at), "by": row.cancelled_by, "reason": row.cancel_reason}
        if row.cancelled_at
        else None,
        "emptied": row.emptied,
        "source": "calendly" if row.source_event else "manual",
        "set_in_calendly": _follows(row, followed),
        "can_edit": can_edit,
    }


@transaction.atomic
def write(user, issue_id, given):
    """Make the item a Meeting, or change its time, place, join link and participants (FR-33.3). Returns what
    `read_for` then gives for it.

    The item is refused as `read_for` leaves it out: a request, an item lent by emergency access and one in a project
    closed to the person all look like an item that does not exist. Nothing of the body goes into a log or a job, and
    nothing is recorded in the audit log, because an entry would carry who meets whom (FR-33.24).
    """
    projects, _ = access.readable(user.id)
    item = Issue.objects.filter(id=issue_id, project__in=projects).select_for_update(of=("self",)).first()
    if not item:
        raise NotFound()
    if not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: item.project_id}):
        raise Refused()
    row = Meeting.objects.filter(issue=item).first() or Meeting(issue=item)
    if not row._state.adding and follows_calendly(row):
        raise Conflict("set_in_calendly", message_key="meetings.set_in_calendly")
    clean = _check(given)

    if (clean["place"], clean["join_url"]) != (row.place, row.join_url):
        # The form has no kind of place, so one that was read from Calendly no longer fits.
        row.place_kind = ""
    row.starts_at, row.ends_at = clean["starts_at"], clean["ends_at"]
    row.place, row.join_url = clean["place"], clean["join_url"]
    row.people = _people(clean["people"], row.people)
    if row.people and row.emptied == Meeting.Emptied.PEOPLE:
        row.emptied = ""
    row.save()

    # FR-33.5: Plane's dates follow at once. The upkeep puts them back if somebody changes them by hand.
    first, last = days(row.starts_at, row.ends_at)
    Issue.all_objects.filter(id=item.id).update(
        type_id=meeting_type().issue_type_id,
        start_date=first,
        target_date=last,
        updated_at=timezone.now(),
        updated_by_id=user.id,
    )
    return read_for(user.id, {item.id})[item.id]


def follows_calendly(row):
    """Whether the time, place, link and participants are Calendly's and not editable here (FR-33.18): a row with a
    `source_event` of a linked event type, while the connection is on. Once the link or the connection is gone, the
    Meeting is one like any other."""
    return _follows(row, calendly_types())


def calendly_types():
    """The event types whose Meetings follow Calendly now: the linked ones, while an organization is connected."""
    return set(links.saved()) if connection.is_connected() else set()


def _follows(row, followed):
    return bool(row.source_event) and row.source_type in followed


def _check(given):
    """The body, cleaned, or `422 invalid_meeting` with a code for each wrong part."""
    if not isinstance(given, dict):
        raise Invalid()
    wrong, clean = {}, {}
    for key in ("starts_at", "ends_at"):
        try:
            clean[key] = fields.clean("datetime", given.get(key))
        except fields.Bad as bad:
            wrong[key] = [bad.code]
        else:
            if clean[key] is None:
                wrong[key] = ["required"]
    if not wrong:
        if clean["ends_at"] <= clean["starts_at"]:
            wrong["ends_at"] = ["ends_before_start"]
        elif clean["ends_at"] - clean["starts_at"] > timedelta(days=MAX_DAYS):
            wrong["ends_at"] = ["lasts_too_long"]

    place = given.get("place") or ""
    if not isinstance(place, str) or not (place := place.strip()).isprintable():
        wrong["place"] = ["invalid"]
    elif len(place) > LONGEST_PLACE:
        wrong["place"] = ["too_long"]
    clean["place"] = place
    try:
        clean["join_url"] = fields.clean("link", given.get("join_url")) or ""
    except fields.Bad as bad:
        wrong["join_url"] = [bad.code]

    clean["people"], problems = _check_people(given.get("people", []))
    if problems:
        wrong["people"] = problems
    if wrong:
        raise Invalid("invalid_meeting", {"fields": wrong}, message_key="meetings.invalid_meeting")
    return clean


def _check_people(given):
    """([{name, email}], problems). Problems are codes, or `{index: {key: [code]}}` for single people."""
    if not isinstance(given, list):
        return [], ["invalid"]
    if len(given) > MAX_PEOPLE:
        return [], ["too_many"]
    clean, problems, seen = [], {}, set()
    for number, person in enumerate(given):
        wrong = {}
        person = person if isinstance(person, dict) else {}
        name, email = person.get("name"), person.get("email") or ""
        if not isinstance(name, str) or not name.strip():
            wrong["name"] = ["required"]
        elif len(name := name.strip()) > LONGEST_NAME or not name.isprintable():
            wrong["name"] = ["too_long" if len(name) > LONGEST_NAME else "invalid"]
        if not isinstance(email, str):
            wrong["email"] = ["not_an_email"]
        elif email := email.strip():
            try:
                if len(email) > LONGEST_EMAIL:
                    raise ValidationError("too long")
                validate_email(email)
            except ValidationError:
                wrong["email"] = ["not_an_email"]
            else:
                if email.lower() in seen:
                    wrong["email"] = ["duplicate"]
                seen.add(email.lower())
        if wrong:
            problems[str(number)] = wrong
        else:
            clean.append({"name": name, "email": email})
    return clean, problems


def _people(given, before):
    """The rows of `people`. Somebody who was already there with the same address keeps their kind and answers; a
    person added here is a guest. An address of an active account shows that account (FR-33.15)."""
    earlier = {person["email"].lower(): person for person in before if person.get("email")}
    accounts = match([person["email"] for person in given if person["email"]])
    rows = []
    for person in given:
        address = person["email"].lower()
        same = earlier.get(address) if address else None
        account = accounts.get(address)
        row = {
            "kind": same.get("kind", "guest") if same else "guest",
            "name": person["name"],
            "email": person["email"],
            "user_id": str(account) if account else None,
        }
        if same and same.get("answers"):
            row["answers"] = same["answers"]
        rows.append(row)
    return rows


def _utc(moment):
    return moment and moment.astimezone(UTC)


def in_use(user_id):
    """Whether a project that the person can read has a Meeting."""
    projects, _ = access.readable(user_id)
    return Meeting.objects.filter(issue__project__in=projects, issue__deleted_at=None).exists()
