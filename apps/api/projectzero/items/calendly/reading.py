# SPDX-License-Identifier: AGPL-3.0-only

"""Reading Calendly into Meetings ("The reading").

    reading.read()     # in the job `meetings.tick`, after the upkeep

Every 15 minutes the active meetings of the organization that start within 60 days are listed. A meeting of an event
type that is not linked is compared in memory and dropped: no line of it reaches a table, a log or the job. For a linked
one, a Meeting is created in the linked project, or the one that exists is brought up to date. Its title, description,
status, labels and the assignees added by hand are the system's and are never written here.

A Meeting of the window that is missing from the list was moved or cancelled, and it is looked at first, at most 50 per
reading. Calendly moves a booking by cancelling it and making a new one: the Meeting then follows the new one, with when
it was moved and from which time. Otherwise it is cancelled, with who cancelled it and why, and its item
gets the project's cancelled status unless it is already completed or cancelled. While missing Meetings
wait, no new one is created, so that a moved booking does not become a second Meeting.

After a Meeting that follows Calendly has ended, its invitees are read once more, and again a day later, for the
host's no-show marks: `no_show` keeps whether all or some were marked, never who. Calendly cannot tell
whether a meeting took place, so this only adds a hint to the question its assignees get (`meeting_ended.py`).

A second reading that starts while one runs ends at once. Correctness does not rest on that: `source_event` is unique,
so a booking makes one Meeting also when two readings meet. Every step can be repeated without harm.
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

from projectzero.core import i18n
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.items import fields, meetings, plane_create, status_sets
from projectzero.items.calendly import client, connection, links
from projectzero.items.meeting_models import Meeting, PersonalCalendly
from projectzero.org import access
from projectzero.org.workspace import system_owner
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
LOCK = "pz:calendly:reading"
LOCK_SECONDS = 15 * 60

# What `_follow` did with one meeting of a linked event type, and `_find` with one that was missing.
CREATED, CHANGED, SAME, WAITING, LEFT = "created", "changed", "same", "waiting", "left"
MOVED, CANCELLED = "moved", "cancelled"
ENDED = "ended"
COUNTS = (CREATED, CHANGED, MOVED, CANCELLED, SAME, WAITING, LEFT, ENDED)
# Plane's groups in which an item stays as it is when Calendly cancels it.


def read(now=None):
    """One reading. Returns its counts, `{"problem": code}` when Calendly failed, or None when it did not run: nothing
    is connected, the token was refused or cannot be read, or another reading runs."""
    now = now or timezone.now()
    valkey = redis_instance()
    if not valkey.set(LOCK, "1", nx=True, ex=LOCK_SECONDS):
        return None
    try:
        credentials = connection.for_read()
        if credentials:
            return _read(*credentials, now)
        return None
    finally:
        valkey.delete(LOCK)


def _read(token, organization, generation, now):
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
                counts[_find(calendly, row_id, listed, now, generation, linked)] += 1
            # Until each missing Meeting was looked at, a new booking may be one of them, moved.
            looked_at = len(missing) <= MOST_MISSING and not counts[WAITING] and time.monotonic() <= stop
            for event in events:
                link = linked.get(event["event_type"])
                if link is None:
                    continue
                if time.monotonic() > stop:
                    counts[WAITING] += 1
                    continue
                full = counts[CREATED] >= MOST_NEW or not looked_at
                counts[_follow(calendly, event, link, now, generation, full=full)] += 1
            for row_id in _ended(linked, now)[:MOST_ENDED]:
                if time.monotonic() > stop:
                    break
                if _read_no_show(calendly, row_id, now, generation, linked):
                    counts[ENDED] += 1
    except client.CalendlyError as error:
        connection.record_reading(now, generation=generation, problem=error.code)
        return {"problem": error.code}
    connection.record_reading(now, generation=generation, counts=counts)
    return counts


def _destination(generation, original):
    """A response belongs to a particular connection and destination. Never reroute it to a replacement."""
    if original is None or not connection.current(generation):
        return None
    live = links.locked(original.event_type)
    if live and live.id == original.id and live.project_id == original.project_id:
        return live
    return None


def _follow(calendly, event, link, now, generation, *, full):
    row = Meeting.objects.filter(source_event=event["uri"]).select_related("issue").first()
    if row is not None:
        if row.is_personal:
            return SAME
        return _update(calendly, row, event, generation, link)
    if full:
        return WAITING
    # A booking is never created once it has started. An archived project gets no new Meetings.
    if event["starts_at"] <= now or link.project.archived_at is not None:
        return LEFT
    invitees = calendly.invitees(event["uri"])
    with transaction.atomic():
        current = _destination(generation, link)
        return _create(event, invitees, current) if current else LEFT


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
                title=event["name"],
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
        # Another reading made it at the same moment.
        return SAME
    except plane_create.NotMade:
        return LEFT
    return CREATED


def _update(calendly, row, event, generation, link):
    """Time, place, join link and hosts as Calendly has them; the people only when Calendly says they changed. A
    Meeting whose item was deleted stays deleted, and an archived one is left alone."""
    if _left_alone(row):
        return SAME
    # Asked before the row is locked, so that no lock waits for Calendly.
    invitees = None
    if (event["updated_at"], event["people"]) != (row.source_updated_at, row.source_people):
        invitees = calendly.invitees(event["uri"])
    with transaction.atomic():
        if not _destination(generation, link):
            return LEFT
        return apply_project(row.id, event, invitees)


def apply_project(row_id, event, invitees):
    """Update an existing project booking, preserving edits on its work item."""
    with transaction.atomic():
        row = Meeting.objects.select_for_update(of=("self",)).select_related("issue").get(id=row_id)
        item = row.issue
        if _left_alone(row) or row.source_event != event["uri"]:
            return SAME
        if row.source_updated_at and event.get("updated_at") and row.source_updated_at > event["updated_at"]:
            return SAME
        # The calendar can be shared with readers who cannot see the project's independently editable title.
        values = {"title": event["name"], **_kept(event)}
        changed = [key for key, value in values.items() if getattr(row, key) != value]
        for key in changed:
            setattr(row, key, values[key])
        hosts, writers = _hosts(event["hosts"], item.project_id)
        # Personal sync can have attached an owner to a project booking. Ownership also grants calendar access.
        if row.owner_id and str(row.owner_id) not in {host["user_id"] for host in hosts}:
            row.owner_id = None
            changed.append("owner")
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
    item was deleted is among them, so that a booking that moves stays deleted."""
    rows = Meeting.objects.filter(
        is_personal=False, source_type__in=linked, starts_at__gte=now, starts_at__lt=now + WINDOW, cancelled_at=None
    ).exclude(source_event=None)
    found = rows.order_by("starts_at", "id").values_list("id", "source_event")
    return [row_id for row_id, event in found if event not in listed]


def _ended(linked, now):
    """The open Meetings of linked event types that ended within 3 days and whose no-show marks are due: never read, or
    read only before a day had passed since the end. The longest ended first."""
    rows = Meeting.objects.filter(
        is_personal=False,
        source_type__in=linked,
        cancelled_at=None,
        ends_at__lte=now,
        ends_at__gt=now - ENDED_FOR,
        issue__isnull=False,
        issue__deleted_at=None,
        issue__archived_at=None,
    ).exclude(source_event=None)
    rows = rows.exclude(issue__state__group__in=status_sets.FINISHED)
    due = Q(no_show_read_at=None) | Q(no_show_read_at__lt=F("ends_at") + MARKED_LATER, ends_at__lte=now - MARKED_LATER)
    return list(rows.filter(due).order_by("ends_at", "id").values_list("id", flat=True))


def _read_no_show(calendly, row_id, now, generation, linked):
    """Whether all, some or none of the invitees are marked. Only that word is kept."""
    row = Meeting.objects.get(id=row_id)
    marked, active = calendly.no_show_counts(row.source_event)
    found = Meeting.NoShow.ALL if active and marked == active else Meeting.NoShow.SOME if marked else ""
    with transaction.atomic():
        if not _destination(generation, linked.get(row.source_type)):
            return False
        return Meeting.objects.filter(id=row_id, source_event=row.source_event, cancelled_at=None).update(
            no_show=found, no_show_read_at=now, updated_at=now
        )


def _find(calendly, row_id, listed, now, generation, linked):
    """What became of one missing Meeting."""
    row = Meeting.objects.get(id=row_id)
    old = calendly.event(row.source_event)
    if old is None or old["active"]:
        # Not moved and not cancelled: it started while the list was read, or Calendly could not say.
        return SAME
    destination, pending = follow_moves(calendly, old, listed)
    invitees = move_invitees(calendly, row, destination, pending)
    with transaction.atomic():
        if not _destination(generation, linked.get(row.source_type)):
            return LEFT
        if pending:
            return remember_move(row_id, old, destination)
        if destination.get("active", True):
            return _move(row_id, old, destination, now, invitees)
        return _cancel(row_id, destination["cancellation"], now, expected=old["uri"])


def follow_moves(calendly, old, listed, *, owns=None):
    """Trace at most five moves per read. A cancellation is final only without a successor."""
    current, seen = old, {old["uri"]}
    for _ in range(5):
        address = calendly.moved_to(current["uri"])
        if not address:
            return current, False
        if address in seen:
            raise client.CalendlyError("no_answer")
        seen.add(address)
        following = listed.get(address) or calendly.event(address, personal=owns is not None)
        if not following:
            raise client.CalendlyError("no_answer")
        if owns and not owns(following):
            # Never attach a new host's booking or inspect the next person's invitees.
            return current, False
        current = following
        if current.get("active", True):
            return current, False
    return current, True


def remember_move(row_id, old, current):
    # Record only the verified URI and leave the original dates and notes unchanged.
    # Delay creating unseen events until the next pass can finish this chain.
    try:
        with transaction.atomic():
            changed = Meeting.objects.filter(pk=row_id, source_event=old["uri"], cancelled_at=None).update(
                source_event=current["uri"], source_updated_at=None, updated_at=timezone.now()
            )
    except IntegrityError as exc:
        raise client.CalendlyError("no_answer") from exc
    return WAITING if changed else SAME


def move_invitees(calendly, row, new, pending):
    """The successor may not be listed for months. Verify its audience before exposing its new Join link."""
    if pending or not new.get("active", True) or _deleted(row) or (not row.is_personal and _left_alone(row)):
        return None
    return calendly.invitees(new["uri"])


def _move(row_id, old, new, now, invitees, *, owner_id=None):
    """Move the booking and its calendar audience together. Tombstones only track the new booking identity."""
    try:
        with transaction.atomic():
            row = Meeting.objects.select_for_update(of=("self",)).select_related("issue").get(id=row_id)
            if row.source_event != old["uri"] or row.cancelled_at is not None:
                return SAME
            visible = not _deleted(row) and (row.is_personal or not _left_alone(row))
            if visible and invitees is None:
                return WAITING
            row.moved_from, row.moved_at = row.starts_at, old["cancellation"]["at"] or now
            row.source_event, row.source_type = new["uri"], new["event_type"]
            row.source_updated_at, row.source_people = None, 0
            row.starts_at, row.ends_at = new["starts_at"], new["ends_at"]
            if visible:
                hosts, writers = _hosts(new["hosts"], row.issue.project_id if row.issue_id else None)
                if not row.is_personal:
                    _assign(row.issue, set(writers) - {host["user_id"] for host in row.hosts})
                if str(row.owner_id) not in {host["user_id"] for host in hosts}:
                    row.owner_id = owner_id
                row.hosts = hosts
                row.people, row.more_people = _people(invitees, new)
                row.source_updated_at, row.source_people = new["updated_at"], new["people"]
                row.title = new["name"]
                for key, value in _kept(new).items():
                    setattr(row, key, value)
            if not _left_alone(row):
                first, last = meetings.days(row.starts_at, row.ends_at)
                Issue.all_objects.filter(id=row.issue_id).update(start_date=first, target_date=last)
            row.save()
    except IntegrityError:
        # The new booking already has its own Meeting: this one was read before the move was. It ends here.
        return _cancel(row_id, old["cancellation"], now, expected=old["uri"])
    return MOVED


def _cancel(row_id, cancellation, now, *, expected=None):
    """The Meeting stays, with who cancelled it and why, and its item is cancelled unless somebody already
    finished or cancelled it."""
    with transaction.atomic():
        row = Meeting.objects.select_for_update(of=("self",)).select_related("issue").get(id=row_id)
        if expected is not None and row.source_event != expected:
            return SAME
        if row.cancelled_at is not None:
            return SAME
        row.cancelled_at = cancellation["at"] or now
        row.cancelled_by = cancellation["by"]
        # A cancellation can arrive after upkeep has already erased the deleted booking.
        row.cancel_reason = "" if _deleted(row) else cancellation["reason"]
        row.save(update_fields=["cancelled_at", "cancelled_by", "cancel_reason", "updated_at"])
        if not _left_alone(row):
            _cancel_item(row.issue)
    return CANCELLED


def _cancel_item(item):
    """The project's first cancelled status, as Plane's window would set it, with Plane's history line and no notice."""
    cancelled = State.objects.filter(project_id=item.project_id, group="cancelled").order_by("sequence").first()
    if cancelled is None or item.state is None or status_sets.is_finished(item.state):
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


def _deleted(row):
    """Match upkeep's deletion rule. An active personal booking has no project item."""
    if row.is_personal:
        return row.owner_id is None
    return row.issue_id is None or row.issue.deleted_at is not None


def _left_alone(row):
    return row.is_personal or _deleted(row) or row.issue.archived_at is not None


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
    the project. A host's address is never kept."""
    # A connected host may use a different address here and in Calendly. Never infer a personal host from email.
    verified = dict(
        PersonalCalendly.objects.filter(
            uri__in=[host["uri"] for host in given if host.get("uri")], user__is_active=True, user__is_bot=False
        ).values_list("uri", "user_id")
    )
    accounts = meetings.match([host["email"] for host in given if host["email"]]) if project_id else {}
    hosts, writers = [], []
    for host in given:
        account = verified.get(host.get("uri")) or accounts.get(host["email"].lower())
        hosts.append({"name": host["name"], "user_id": str(account) if account else None})
        if project_id and account and access.can(account, PROJECT_ITEMS_WRITE, {PROJECT: project_id}):
            writers.append(str(account))
    return hosts, writers


def _assign(item, people):
    """New hosts become assignees. Nobody is taken off: an assignee may have been added by hand."""
    have = set(map(str, IssueAssignee.objects.filter(issue=item).values_list("assignee_id", flat=True)))
    with crum.impersonate(system_owner()):
        for person in sorted(set(people) - have):
            IssueAssignee(issue=item, project_id=item.project_id, assignee_id=person).save()


def _people(invitees, event):
    """`(people, more_people)`: those who booked with their answers, then the guests. An address that is not one is
    left out; one of an active account shows that account and nothing more."""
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
    # Include the active invitees beyond our display limit, even when spread over several pages.
    more = max(0, event["people"] - len(invitees)) + max(0, len(rows) - meetings.MAX_PEOPLE)
    return rows[: meetings.MAX_PEOPLE], more


def _address(email):
    try:
        validate_email(email)
    except ValidationError:
        return ""
    return email
