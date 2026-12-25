# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Attendance is independent of project membership. Grants are one hop only."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models.expressions import RawSQL

from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound
from projectzero.core.permissions import PROJECT
from projectzero.items import fields, meetings, status_sets
from projectzero.items.meeting_models import CalendarShare, Meeting
from projectzero.org import access, people, service_accounts
from projectzero.org.access import scoped
from plane.db.models import IssueAssignee


def label(user):
    name = f"{user.first_name} {user.last_name}".strip()
    return {"id": str(user.id), "name": name or user.display_name}


def shared_by(viewer_id):
    grants = CalendarShare.objects.filter(viewer_id=viewer_id).values("owner_id")
    return people.active().filter(pk__in=grants).order_by("display_name", "pk")


def shared_with(owner_id):
    grants = CalendarShare.objects.filter(owner_id=owner_id).values("viewer_id")
    return people.active().filter(pk__in=grants).order_by("display_name", "pk")


def set_share(user_id, viewer_id, grant):
    if user_id == viewer_id:
        raise Invalid()
    if grant:
        if not people.active().filter(pk=viewer_id).exists():
            raise NotFound()
        CalendarShare.objects.get_or_create(owner_id=user_id, viewer_id=viewer_id)
    else:
        CalendarShare.objects.filter(owner_id=user_id, viewer_id=viewer_id).delete()


def interval(start, end):
    try:
        start, end = fields.clean("datetime", start), fields.clean("datetime", end)
    except fields.Bad:
        raise Invalid() from None
    if not start or not end or not timedelta() < end - start <= timedelta(days=93):
        raise Invalid()
    return start, end


# Check the invited address and account together on every read, including dashboard counts.
# Invitations from the coworker picker are by ID alone and keep working after an email change.
_ATTENDING = """
    SELECT meeting.id
    FROM pz_items_meeting AS meeting
    CROSS JOIN LATERAL jsonb_array_elements(meeting.people) AS guest
    JOIN users AS member ON member.id::text = guest ->> 'user_id'
    WHERE member.id = ANY(%s::uuid[]) AND member.is_active AND NOT member.is_bot
      AND (COALESCE(guest ->> 'email', '') = '' OR LOWER(guest ->> 'email') = LOWER(member.email))
"""


def on_calendars(ids):
    """Select each appointment once, including when several attendees shared their calendars."""
    visible = Q(owner_id__in=ids) | Q(owner=None, source_event=None, issue__created_by_id__in=ids)
    visible |= Q(pk__in=RawSQL(_ATTENDING, [list(ids)]))
    for pk in ids:
        visible |= Q(hosts__contains=[{"user_id": str(pk)}])
    live_project = Q(
        issue__isnull=False,
        issue__deleted_at=None,
        issue__archived_at=None,
        issue__project__deleted_at=None,
        issue__project__archived_at=None,
        issue__is_draft=False,
    )
    return Meeting.objects.filter(visible, Q(is_personal=True, owner__isnull=False) | live_project)


@service_accounts.register_owned("meetings")
def _own(account_id):
    return on_calendars({str(account_id)}).exists()


def open_tasks(viewer_id, calendars):
    """All currently open assignments, independent of the selected month. Never count meetings twice as tasks."""
    items = (
        scoped.work_items(viewer_id)
        .queryset.filter(completed_at=None, pz_meeting__isnull=True)
        .exclude(state__group__in=status_sets.FINISHED)
    )
    counts = (
        IssueAssignee.objects.filter(issue__in=items, assignee_id__in=calendars, deleted_at=None)
        .order_by()
        .values("assignee_id")
        .annotate(total=Count("issue_id", distinct=True))
    )
    return dict.fromkeys(calendars, 0) | {str(row["assignee_id"]): row["total"] for row in counts}


def appointments(user, start, end, grants):
    rows = on_calendars(grants | {str(user.id)}).filter(starts_at__lt=end, ends_at__gt=start)
    return rows.select_related("owner", "issue__project", "issue__created_by", "issue__state").order_by(
        "starts_at", "pk"
    )


def meeting_rows(rows, user, grants):
    held = access.held(user.id)
    projects = {pk: held[PROJECT, pk].tier for pk in access.readable(user.id)[0].values_list("id", flat=True)}
    emails = {guest["email"] for row in rows for guest in row.people if guest.get("email") and guest.get("user_id")}
    matches = meetings.match(emails) if emails else {}
    return [describe(row, user, grants, projects, matches) for row in rows]


def directory(user, start, end):
    owners = [label(person) for person in shared_by(user.id)]
    grants = {p["id"] for p in owners}
    rows = appointments(user, start, end, grants)
    return {
        "results": meeting_rows(rows, user, grants),
        "shared_by": owners,
        "open_tasks": open_tasks(user.id, grants | {str(user.id)}),
        "shared_with": [label(person) for person in shared_with(user.id)],
    }


def _named(record, user, matches):
    pk = record.get("user_id")
    name = record.get("name") or ""
    email = (record.get("email") or "").lower()
    if pk and email and str(matches.get(email)) != pk:
        pk = None
    # Calendly uses the guest's address as the name when no name is available.
    if not name or name.strip().lower() == email:
        name = i18n.t("meetings.guest", i18n.locale_of(user))
    return {"id": pk, "name": name}


def describe(row, user, grants=(), projects=(), matches=None):
    """Meeting details only. Even if a calendar is shared, never include answers or project notes."""
    owner = row.owner
    if not owner and not row.source_event and row.issue_id:
        owner = row.issue.created_by
    matches = matches or {}
    host = label(owner) if owner else (_named(row.hosts[0], user, matches) if row.hosts else None)
    hosts = {h["user_id"] for h in row.hosts if h.get("user_id")}
    if owner:
        hosts.add(str(owner.pk))
    attendees, present = [], set()
    for record in [*row.hosts, *row.people]:
        person = _named(record, user, matches)
        pk = person["id"]
        if (pk and pk in present) or person == host:
            continue
        if pk:
            present.add(pk)
            if host and pk == host["id"]:
                continue
        attendees.append(person)
    me = str(user.id)
    accessible = (
        row.issue_id
        and row.issue.project_id in projects
        and (
            row.issue.project.guest_view_all_features
            or row.issue.created_by_id == user.id
            or projects[row.issue.project_id] > 5
        )
    )
    title = row.issue.name if accessible else row.title
    return {
        "id": row.id,
        "title": title or i18n.t("meetings.type", i18n.locale_of(user)),
        "starts_at": row.starts_at,
        "ends_at": row.ends_at,
        "place": row.place,
        "join_url": row.join_url,
        "host": host,
        "attendees": attendees,
        "hosting": me in hosts,
        "attending": me in present and me not in hosts,
        "shared_by": sorted(set(grants) & (hosts | present)),
        "source": "calendly" if row.source_event else "manual",
        "cancelled": row.cancelled_at is not None
        or bool(row.issue_id and row.issue.state_id and row.issue.state.group == "cancelled"),
        "can_edit": row.is_personal and row.owner_id == user.id and not row.source_event,
        "item_key": f"{row.issue.project.identifier}-{row.issue.sequence_id}" if accessible else None,
    }


def _values(user, data):
    ids = set(data.get("attendee_ids", [])) - {user.id}
    members = people.active().filter(id__in=ids).order_by("display_name", "pk")
    attendees = [{"user_id": str(p.id), "name": label(p)["name"], "email": "", "kind": "guest"} for p in members]
    if len(attendees) != len(ids):
        raise Invalid()
    title = data["title"].strip()
    if not title or not title.isprintable():
        raise Invalid()
    validated = meetings.check(data)
    return {
        "title": title,
        "people": attendees,
        **{key: validated[key] for key in ("starts_at", "ends_at", "place", "join_url")},
    }


def owned(user, pk):
    row = Meeting.objects.select_for_update().filter(pk=pk, owner=user, is_personal=True, source_event=None).first()
    if not row:
        raise NotFound()
    return row


@transaction.atomic
def create(user, data):
    """The client's UUID is an idempotency key. A retry never replaces existing details."""
    values = _values(user, data)
    try:
        with transaction.atomic():
            row = Meeting.objects.create(id=data["id"], owner=user, is_personal=True, **values)
    except IntegrityError:
        return describe(owned(user, data["id"]), user), False
    return describe(row, user), True


@transaction.atomic
def update(user, pk, data):
    row = owned(user, pk)
    for key, value in _values(user, data).items():
        setattr(row, key, value)
    row.save()
    return describe(row, user)
