# SPDX-License-Identifier: AGPL-3.0-only

"""Reading Calendly into Meetings (design 11.12, "The reading", FR-33.12 to FR-33.20).

    reading.read()     # in the job `meetings.tick`, after the upkeep

Every 15 minutes the active meetings of the organization that start within 60 days are listed. A meeting of an event
type that is not linked is compared in memory and dropped: no line of it reaches a table, a log or the job
(FR-33.13). For a linked one, a Meeting is created in the linked project, or the one that exists is brought up to
date. Its title, description, status, labels and the assignees added by hand are the system's and are never written
here (FR-33.18). A booking that is missing from the list, because it was moved or cancelled, is TK-237's.

A second reading that starts while one runs ends at once. Correctness does not rest on that: `source_event` is unique,
so a booking makes one Meeting also when two readings meet (FR-33.20). Every step can be repeated without harm.
"""

import time
from datetime import timedelta

import crum
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone

from orgdesk.core import i18n, secrets
from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items import fields, meetings, plane_create
from orgdesk.items.calendly import client, connection, links
from orgdesk.items.meeting_models import Meeting
from orgdesk.org import access
from orgdesk.org.workspace import system_owner
from plane.db.models import Issue, IssueAssignee
from plane.settings.redis import redis_instance

WINDOW = timedelta(days=connection.WINDOW_DAYS)
# The rest come with the next reading.
MOST_NEW = 100
# The next reading goes on where this one stopped.
LONGEST_SECONDS = 10 * 60
LOCK = "od:calendly:reading"
LOCK_SECONDS = 15 * 60

# What `_follow` did with one meeting of a linked event type.
CREATED, CHANGED, SAME, WAITING, LEFT = "created", "changed", "same", "waiting", "left"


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
    counts = dict.fromkeys((CREATED, CHANGED, SAME, WAITING, LEFT), 0)
    stop = time.monotonic() + LONGEST_SECONDS
    try:
        with client.open(token) as calendly:
            for event in calendly.scheduled_events(organization, now, now + WINDOW):
                link = linked.get(event["event_type"])
                if link is None:
                    continue
                if time.monotonic() > stop:
                    counts[WAITING] += 1
                    continue
                counts[_follow(calendly, event, link, now, full=counts[CREATED] >= MOST_NEW)] += 1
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
