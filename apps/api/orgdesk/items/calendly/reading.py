# SPDX-License-Identifier: AGPL-3.0-only

"""Reading Calendly into Meetings (design 11.12, "The reading", FR-33.12 to FR-33.20).

    reading.read()     # in the job `meetings.tick`, after the upkeep

Every 15 minutes the active meetings of the organization that start within 60 days are listed. A meeting of an event
type that is not linked is compared in memory and dropped: no line of it reaches a table, a log or the job
(FR-33.13). For a linked one, a Meeting is created in the linked project, or the one that exists is brought up to
date. Its title, description, status, labels and the assignees added by hand are the system's and are never written
here (FR-33.18).

A Meeting of the window that is missing from the list was moved or cancelled, and it is looked at first, at most 50 per
reading. Calendly moves a booking by cancelling it and making a new one: the Meeting then follows the new one, with when
it was moved and from which time (FR-33.16). Otherwise it is cancelled, with who cancelled it and why, and its item
gets the project's cancelled status unless it is already completed or cancelled (FR-33.17). While missing Meetings
wait, no new one is created, so that a moved booking does not become a second Meeting.

After a Meeting that follows Calendly has ended, its invitees are read once more, and again a day later, for the
host's no-show marks (FR-33.33): `no_show` keeps whether all or some were marked, never who. Calendly cannot tell
whether a meeting took place, so this only adds a hint to the question its assignees get (`meeting_ended.py`).

A second reading that starts while one runs ends at once. Correctness does not rest on that: `source_event` is unique,
so a booking makes one Meeting also when two readings meet (FR-33.20). Every step can be repeated without harm.
"""

import json
import time
from datetime import timedelta

import crum
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from orgdesk.core import i18n, secrets
from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items import fields, meetings, plane_create
from orgdesk.items.calendly import client, connection, links
from orgdesk.items.meeting_models import Meeting
from orgdesk.org import access
from orgdesk.org.workspace import system_owner
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import Issue, IssueAssignee, State
from plane.utils.host import base_host
from plane.settings.redis import redis_instance

WINDOW = timedelta(days=connection.WINDOW_DAYS)
# The rest come with the next reading.
MOST_NEW = 100
MOST_MISSING = 50
MOST_ENDED = 50
# The no-show marks of a Meeting are read after it ended and again a day after the end, while it is open.
ENDED_FOR = timedelta(days=3)
MARKED_LATER = timedelta(days=1)
# The next reading goes on where this one stopped.
LONGEST_SECONDS = 10 * 60
LOCK = "od:calendly:reading"
LOCK_SECONDS = 15 * 60

# What `_follow` did with one meeting of a linked event type, and `_find` with one that was missing.
CREATED, CHANGED, SAME, WAITING, LEFT = "created", "changed", "same", "waiting", "left"
MOVED, CANCELLED = "moved", "cancelled"
ENDED = "ended"
COUNTS = (CREATED, CHANGED, MOVED, CANCELLED, SAME, WAITING, LEFT, ENDED)
# Plane's groups in which an item stays as it is when Calendly cancels it.
CLOSED = ("completed", "cancelled")


def read(now=None):
    """One reading. Returns its counts, `{"problem": code}` when Calendly failed, or None when it did not run: nothing
    is connected, the token was refused or cannot be read, or another reading runs."""
    now = now or timezone.now()
    token = secrets.get_value(connection.TOKEN)
    if not connection.is_connected() or not token or connection.status().get("state") == "refused":
        return None
    valkey = redis_instance()
    if not valkey.set(LOCK, "1", nx=True, ex=LOCK_SECONDS):
        return None
    try:
        return _read(token, secrets.get_value(connection.ORGANIZATION), now)
    finally:
        valkey.delete(LOCK)


def _read(token, organization, now):
    linked = links.saved()
    counts = dict.fromkeys(COUNTS, 0)
    stop = time.monotonic() + LONGEST_SECONDS
    try:
        with client.open(token) as calendly:
            events = calendly.scheduled_events(organization, now, now + WINDOW)
            listed = {event["uri"]: event for event in events}
            missing = _missing(linked, listed, now)
            for row_id in missing[:MOST_MISSING]:
                if time.monotonic() > stop:
                    break
                counts[_find(calendly, row_id, listed, now)] += 1
            # Until each missing Meeting was looked at, a new booking may be one of them, moved.
            looked_at = len(missing) <= MOST_MISSING and time.monotonic() <= stop
            for event in events:
                link = linked.get(event["event_type"])
                if link is None:
                    continue
                if time.monotonic() > stop:
                    counts[WAITING] += 1
                    continue
                full = counts[CREATED] >= MOST_NEW or not looked_at
                counts[_follow(calendly, event, link, now, full=full)] += 1
            for row_id in _ended(linked, now)[:MOST_ENDED]:
                if time.monotonic() > stop:
                    break
                _read_no_show(calendly, row_id, now)
                counts[ENDED] += 1
    except client.CalendlyError as error:
        connection.record_reading(now, problem=error.code)
        return {"problem": error.code}
    connection.record_reading(now, counts=counts)
    return counts


def _follow(calendly, event, link, now, *, full):
    row = Meeting.objects.filter(source_event=event["uri"]).select_related("issue").first()
    if row is not None:
        return _update(calendly, row, event)
    if full:
        return WAITING
    # FR-33.13: a booking is never created once it has started. An archived project gets no new Meetings.
    if event["starts_at"] <= now or link.project.archived_at is not None:
        return LEFT
    return _create(event, calendly.invitees(event["uri"]), link)


def _create(event, invitees, link):
    """The work item as Plane's window makes it, by the system and with Plane's history line but no notice, then the
    Meeting beside it."""
    project = link.project
    hosts, writers = _hosts(event["hosts"], project.id)
    people, more = _people(invitees, event)
    first, last = meetings.days(event["starts_at"], event["ends_at"])
    written = {
        "name": event["name"] or link.name or i18n.t("meetings.type", OrgSettings.get().default_locale),
        "type": str(meetings.meeting_type().issue_type_id),
        "assignee_ids": [str(writer) for writer in writers],
        "start_date": first.isoformat(),
        "target_date": last.isoformat(),
    }
    try:
        with transaction.atomic(), crum.impersonate(system_owner()):
            item = plane_create.create_item(project, written)
            Meeting.objects.create(
                issue=item,
                source_event=event["uri"],
                source_type=event["event_type"],
                source_updated_at=event["updated_at"],
                source_people=event["people"],
                hosts=hosts,
                people=people,
                more_people=more,
                **_kept(event),
            )
            plane_create.after_create([(item, written)], project.workspace.slug, notify=False)
    except IntegrityError:
        # Another reading made it at the same moment (FR-33.20).
        return SAME
    except plane_create.NotMade:
        return LEFT
    return CREATED


def _update(calendly, row, event):
    """Time, place, join link and hosts as Calendly has them; the people only when Calendly says they changed. A
    Meeting whose item was deleted stays deleted (FR-33.19), and an archived one is left alone."""
    if _left_alone(row):
        return SAME
    # Asked before the row is locked, so that no lock waits for Calendly.
    invitees = None
    if (event["updated_at"], event["people"]) != (row.source_updated_at, row.source_people):
        invitees = calendly.invitees(event["uri"])
    with transaction.atomic():
        row = Meeting.objects.select_for_update(of=("self",)).select_related("issue").get(id=row.id)
        item = row.issue
        if _left_alone(row):
            return SAME
        changed = [key for key, value in _kept(event).items() if getattr(row, key) != value]
        for key in changed:
            setattr(row, key, _kept(event)[key])
        hosts, writers = _hosts(event["hosts"], item.project_id)
        if hosts != row.hosts:
            _assign(item, set(writers) - {host["user_id"] for host in row.hosts})
            row.hosts = hosts
            changed.append("hosts")
        if invitees is not None:
            row.people, row.more_people = _people(invitees, event)
            row.source_updated_at, row.source_people = event["updated_at"], event["people"]
            changed += ["people", "more_people", "source_updated_at", "source_people"]
        if not changed:
            return SAME
        row.save(update_fields=[*changed, "updated_at"])
        first, last = meetings.days(row.starts_at, row.ends_at)
        Issue.all_objects.filter(id=item.id).exclude(start_date=first, target_date=last).update(
            start_date=first, target_date=last
        )
    return CHANGED


def _missing(linked, listed, now):
    """The Meetings that follow a linked event type, start in the window and are not listed, soonest first. One whose
    item was deleted is among them, so that a booking that moves stays deleted (FR-33.19)."""
    rows = Meeting.objects.filter(
        source_type__in=linked, starts_at__gte=now, starts_at__lt=now + WINDOW, cancelled_at=None
    ).exclude(source_event=None)
    found = rows.order_by("starts_at", "id").values_list("id", "source_event")
    return [row_id for row_id, event in found if event not in listed]


def _ended(linked, now):
    """The open Meetings of linked event types that ended within 3 days and whose no-show marks are due: never read, or
    read only before a day had passed since the end. The longest ended first."""
    rows = Meeting.objects.filter(
        source_type__in=linked,
        cancelled_at=None,
        ends_at__lte=now,
        ends_at__gt=now - ENDED_FOR,
        issue__isnull=False,
        issue__deleted_at=None,
        issue__archived_at=None,
    ).exclude(source_event=None)
    rows = rows.exclude(issue__state__group__in=CLOSED)
    due = Q(no_show_read_at=None) | Q(no_show_read_at__lt=F("ends_at") + MARKED_LATER, ends_at__lte=now - MARKED_LATER)
    return list(rows.filter(due).order_by("ends_at", "id").values_list("id", flat=True))


def _read_no_show(calendly, row_id, now):
    """Whether all, some or none of the invitees are marked. Only that word is kept."""
    row = Meeting.objects.get(id=row_id)
    invitees = calendly.invitees(row.source_event)
    marked = sum(1 for invitee in invitees if invitee["no_show"])
    found = Meeting.NoShow.ALL if invitees and marked == len(invitees) else Meeting.NoShow.SOME if marked else ""
    Meeting.objects.filter(id=row_id).update(no_show=found, no_show_read_at=now, updated_at=now)


def _find(calendly, row_id, listed, now):
    """What became of one missing Meeting."""
    row = Meeting.objects.get(id=row_id)
    old = calendly.event(row.source_event)
    if old is None or old["active"]:
        # Not moved and not cancelled: it started while the list was read, or Calendly could not say.
        return SAME
    moved_to = calendly.moved_to(row.source_event)
    new = (listed.get(moved_to) or calendly.event(moved_to)) if moved_to else None
    if new is not None and new.get("active", True):
        return _move(row_id, old, new, now)
    return _cancel(row_id, old["cancellation"], now)


def _move(row_id, old, new, now):
    """FR-33.16. The same Meeting, at the new booking's time and place. Its people are read again when the new booking
    is listed; a Meeting whose item was deleted only follows, so that it is not created again."""
    try:
        with transaction.atomic():
            row = Meeting.objects.select_for_update(of=("self",)).select_related("issue").get(id=row_id)
            if row.source_event != old["uri"] or row.cancelled_at is not None:
                return SAME
            row.moved_from, row.moved_at = row.starts_at, old["cancellation"]["at"] or now
            row.source_event, row.source_type = new["uri"], new["event_type"]
            row.source_updated_at, row.source_people = None, 0
            row.starts_at, row.ends_at = new["starts_at"], new["ends_at"]
            if not _left_alone(row):
                for key, value in _kept(new).items():
                    setattr(row, key, value)
                first, last = meetings.days(row.starts_at, row.ends_at)
                Issue.all_objects.filter(id=row.issue_id).update(start_date=first, target_date=last)
            row.save()
    except IntegrityError:
        # The new booking already has its own Meeting: this one was read before the move was. It ends here.
        return _cancel(row_id, old["cancellation"], now)
    return MOVED


def _cancel(row_id, cancellation, now):
    """FR-33.17. The Meeting stays, with who cancelled it and why, and its item is cancelled unless somebody already
    finished or cancelled it."""
    with transaction.atomic():
        row = Meeting.objects.select_for_update(of=("self",)).select_related("issue").get(id=row_id)
        if row.cancelled_at is not None:
            return SAME
        row.cancelled_at = cancellation["at"] or now
        row.cancelled_by = cancellation["by"]
        row.cancel_reason = cancellation["reason"]
        row.save(update_fields=["cancelled_at", "cancelled_by", "cancel_reason", "updated_at"])
        if not _left_alone(row):
            _cancel_item(row.issue)
    return CANCELLED


def _cancel_item(item):
    """The project's first cancelled status, as Plane's window would set it, with Plane's history line and no notice."""
    cancelled = State.objects.filter(project_id=item.project_id, group="cancelled").order_by("sequence").first()
    if cancelled is None or item.state is None or item.state.group in CLOSED:
        return
    before = {"state_id": str(item.state_id)}
    written = {"state_id": str(cancelled.id)}
    with crum.impersonate(system_owner()):
        body = IssueCreateSerializer(
            item,
            data=written,
            partial=True,
            context={"project_id": item.project_id, "workspace_id": item.workspace_id},
        )
        body.is_valid(raise_exception=True)
        body.save()
    transaction.on_commit(
        lambda: issue_activity.delay(
            type="issue.activity.updated",
            requested_data=json.dumps(written),
            actor_id=str(system_owner().id),
            issue_id=str(item.id),
            project_id=str(item.project_id),
            current_instance=json.dumps(before),
            epoch=int(timezone.now().timestamp()),
            notification=False,
            origin=base_host(None, is_app=True),
        ),
        robust=True,
    )


def _left_alone(row):
    item = row.issue
    return item is None or item.deleted_at is not None or item.archived_at is not None


def _kept(event):
    """The columns that are Calendly's while the Meeting follows it. A join link that is not one is left out."""
    try:
        join_url = fields.clean("link", event["join_url"]) or ""
    except fields.Bad:
        join_url = ""
    return {
        "starts_at": event["starts_at"],
        "ends_at": event["ends_at"],
        "place_kind": event["place_kind"],
        "place": event["place"],
        "join_url": join_url,
        "join_state": event["join_state"],
    }


def _hosts(given, project_id):
    """`hosts` by name, and the hosts who may be assigned: active accounts with Calendly's address that may write in
    the project (FR-33.14). A host's address is never kept."""
    accounts = meetings.match([host["email"] for host in given if host["email"]])
    hosts, writers = [], []
    for host in given:
        account = accounts.get(host["email"].lower()) if host["email"] else None
        hosts.append({"name": host["name"], "user_id": str(account) if account else None})
        if account and access.can(account, PROJECT_ITEMS_WRITE, {PROJECT: project_id}):
            writers.append(str(account))
    return hosts, writers


def _assign(item, people):
    """New hosts become assignees. Nobody is taken off: an assignee may have been added by hand (FR-33.18)."""
    have = set(map(str, IssueAssignee.objects.filter(issue=item).values_list("assignee_id", flat=True)))
    with crum.impersonate(system_owner()):
        for person in sorted(set(people) - have):
            IssueAssignee(issue=item, project_id=item.project_id, assignee_id=person).save()


def _people(invitees, event):
    """`(people, more_people)`: those who booked with their answers, then the guests. An address that is not one is
    left out; one of an active account shows that account and nothing more (FR-33.15)."""
    rows, seen = [], set()
    for kind, name, email, answers in [
        *(("invitee", each["name"], each["email"], each["answers"]) for each in invitees),
        *(("guest", "", email, []) for email in event["guests"]),
    ]:
        email = _address(email)
        if email and email.lower() in seen:
            continue
        seen.add(email.lower())
        if not (name or email):
            continue
        row = {"kind": kind, "name": name or email, "email": email, "user_id": None}
        if answers:
            row["answers"] = answers
        rows.append(row)
    accounts = meetings.match([row["email"] for row in rows if row["email"]])
    for row in rows:
        account = accounts.get(row["email"].lower()) if row["email"] else None
        row["user_id"] = str(account) if account else None
    # Those Calendly counts beyond the first page of invitees.
    more = max(0, event["people"] - len(invitees)) + max(0, len(rows) - meetings.MAX_PEOPLE)
    return rows[: meetings.MAX_PEOPLE], more


def _address(email):
    try:
        validate_email(email)
    except ValidationError:
        return ""
    return email
