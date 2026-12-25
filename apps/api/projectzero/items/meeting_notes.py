# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Local meeting notes and one deliberate work item conversion per saved action."""

from crum import impersonate
from django.db import transaction
from django.db.models import Q
from django.utils.html import format_html_join

from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_READ
from projectzero.items import calendar
from projectzero.items.meeting_models import Meeting, MeetingFollowUp
from projectzero.org import access
from projectzero.org.access.scoped import work_items
from projectzero.org.workspace import the_workspace
from plane.app.serializers import IssueCreateSerializer

TEXT_KEYS = ("description", "agenda", "outcomes")
TEXT_LIMIT = 10000
ACTION_LIMIT = 50
ACTION_TEXT_LIMIT = 255


def _readable_items(user):
    projects, _ = access.readable(user.id)
    regular = {
        place[PROJECT]
        for place in access.places_with(user.id, PROJECT_READ)
        if access.tier(user.id, place[PROJECT]) > 5
    }
    return (
        work_items(user.id)
        .queryset.filter(project__in=projects, project__archived_at=None)
        .filter(Q(project_id__in=regular) | Q(project__guest_view_all_features=True) | Q(created_by=user))
    )


def _meeting(user, *, lock=False, **where):
    calendars = {user.id, *calendar.shared_by(user.id).values_list("id", flat=True)}
    direct = calendar.on_calendars(calendars).values("id")
    items = _readable_items(user).values("id")
    rows = Meeting.objects.filter(Q(id__in=direct) | Q(issue_id__in=items), **where)
    if lock:
        rows = rows.select_for_update(of=("self",))
    row = rows.select_related("issue").first()
    if row is None:
        raise NotFound()
    return row


def _hosts(row):
    hosts = {host["user_id"] for host in row.hosts if host.get("user_id")}
    owner = row.owner_id
    if owner is None and not row.source_event and row.issue_id:
        owner = row.issue.created_by_id
    return hosts | ({str(owner)} if owner else set())


def _require_host(user, row):
    if str(user.id) not in _hosts(row):
        raise Refused()


def _targets(user):
    projects, _ = access.readable(user.id)
    writable = {place[PROJECT] for place in access.places_with(user.id, PROJECT_ITEMS_WRITE)}
    return projects.filter(id__in=writable, archived_at=None, workspace=the_workspace())


def _shape(user, row):
    notes = row.notes
    follow_ups = {str(action): item for action, item in row.follow_ups.values_list("action_id", "issue_id")}
    items = {
        pk: {"id": pk, "ref": f"{project}-{number}"}
        for pk, project, number in _readable_items(user)
        .filter(pk__in=follow_ups.values())
        .values_list("id", "project__identifier", "sequence_id")
    }
    host = str(user.id) in _hosts(row)
    return {
        "meeting_id": row.pk,
        "revision": notes.get("revision", 0),
        **{key: notes.get(key, "") for key in TEXT_KEYS},
        "actions": [
            {
                **action,
                "converted": action["id"] in follow_ups,
                "task": items.get(follow_ups.get(action["id"])),
            }
            for action in notes.get("actions", [])
        ],
        "can_edit": host,
        "destinations": list(_targets(user).order_by("name", "id").values("id", "name")) if host else [],
    }


def read(user, **where):
    return _shape(user, _meeting(user, **where))


@transaction.atomic
def save(user, meeting_id, clean):
    row = _meeting(user, lock=True, pk=meeting_id)
    _require_host(user, row)
    actions = [{"id": str(action["id"]), "text": action["text"]} for action in clean["actions"]]
    if len({action["id"] for action in actions}) != len(actions):
        raise Invalid()
    notes = {key: clean[key] for key in TEXT_KEYS} | {"actions": actions}
    previous = {key: row.notes.get(key, "") for key in TEXT_KEYS} | {"actions": row.notes.get("actions", [])}
    if previous != notes:
        revision = row.notes.get("revision", 0)
        if clean["revision"] != revision:
            raise Conflict()
        row.notes = notes | {"revision": revision + 1}
        row.save(update_fields=["notes", "updated_at"])
    return _shape(user, row)


@transaction.atomic
def convert(user, meeting_id, action_id, clean):
    row = _meeting(user, lock=True, pk=meeting_id)
    _require_host(user, row)
    if not any(action["id"] == str(action_id) for action in row.notes.get("actions", [])):
        raise NotFound()
    if row.follow_ups.filter(action_id=action_id).exists():
        return _shape(user, row), False

    target = _targets(user).select_for_update().filter(pk=clean["project_id"]).first()
    if target is None:
        raise NotFound()
    description = format_html_join("", "<p>{}</p>", ((line,) for line in clean["description"].splitlines()))
    serializer = IssueCreateSerializer(
        data={"name": clean["title"], "description_html": description},
        context={
            "project_id": target.id,
            "workspace_id": target.workspace_id,
            "default_assignee_id": target.default_assignee_id,
        },
    )
    if not serializer.is_valid():
        raise Invalid()
    with impersonate(user):
        item = serializer.save()
    MeetingFollowUp.objects.create(meeting=row, action_id=action_id, issue_id=item.pk)
    return _shape(user, row), True
