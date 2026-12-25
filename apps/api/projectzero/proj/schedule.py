# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Interactive timeline. Plane owns dates and blockers. Only the scheduling details live alongside them."""

import json
from collections import defaultdict
from datetime import date, timedelta
from graphlib import CycleError, TopologicalSorter
from typing import NamedTuple
from uuid import UUID

from django.core import signing
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, connection, transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.items.field_models import ItemType
from projectzero.org import access
from projectzero.org.access import places
from projectzero.org.gate.project import WRITE_LEVEL
from projectzero.proj.timeline_models import Dependency
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import (
    create_issue_relation_activity,
    delete_issue_relation_activity,
    update_issue_activity,
)
from plane.db.models import IssueRelation, ProjectMember

MAX_IDS = 1000
MAX_DELAY = 3650
BLOCK = "blocked_by"
FS = Dependency.Kind.FINISH_START


def _invalid():
    return Invalid("invalid_schedule", message_key="timeline.invalid_schedule")


def _conflict(code):
    return Conflict(code, message_key=f"timeline.{code}")


def _uuid(raw):
    if not isinstance(raw, str):
        raise _invalid()
    try:
        return UUID(raw)
    except ValueError:
        raise _invalid() from None


def items_of(user):
    projects = [p[PROJECT] for p in access.places_with(user.id, PROJECT_ITEMS_WRITE) if PROJECT in p]
    editable = ProjectMember.objects.filter(
        member=user,
        member__is_active=True,
        project_id=OuterRef("project_id"),
        project_id__in=projects,
        is_active=True,
        role__gte=WRITE_LEVEL,
    )
    meeting = ItemType.objects.filter(key="meeting", issue_type_id=OuterRef("type_id"))
    return access.scoped.work_items(user.id).queryset.annotate(
        writable=Exists(editable) & ~Exists(meeting) & Q(pz_meeting__isnull=True)
    )


def required(items, ids):
    found = {row.pk: row for row in items.filter(pk__in=ids).order_by("pk")}
    if found.keys() != set(ids):
        raise NotFound()
    if any(not row.writable for row in found.values()):
        raise Refused()
    return found


def _for_update(user):
    # A pair of row locks misses simultaneous links on disjoint paths. Coordinate with native Plane writes too.
    with connection.cursor() as cursor:
        cursor.execute("LOCK TABLE issue_relations IN SHARE ROW EXCLUSIVE MODE")
    return items_of(user).select_for_update(of=("self",))


class Edge(NamedTuple):
    source: UUID
    target: UUID
    kind: str
    delay: int

    def show(self, visible):
        # Even a delay can disclose information about the other project.
        public = self.source in visible and self.target in visible
        return {
            "from": self.source if self.source in visible else None,
            "to": self.target if self.target in visible else None,
            "type": self.kind if public else FS,
            "delay": self.delay if public else 0,
        }


def _edges(where):
    # Plane stores "target is blocked by source". Never let a queue item become even an anonymous neighbor.
    projects = places.projects()
    relations = IssueRelation.objects.filter(
        where,
        relation_type=BLOCK,
        issue__deleted_at=None,
        related_issue__deleted_at=None,
        issue__project__in=projects,
        related_issue__project__in=projects,
    ).order_by("id")
    for source, target, kind, delay in relations.values_list(
        "related_issue_id", "issue_id", "pz_dependency__kind", "pz_dependency__delay"
    ):
        yield Edge(source, target, kind or FS, delay or 0)


def read(user, data):
    ids = data.get("ids")
    if not isinstance(ids, list) or len(ids) > MAX_IDS:
        raise _invalid()
    items = items_of(user)
    milestone = ItemType.objects.filter(
        issue_type_id=OuterRef("type_id"),
        project_id=OuterRef("project_id"),
        category=ItemType.Category.TASK,
        issue_type__workspace_id=OuterRef("workspace_id"),
        issue_type__deleted_at=None,
        is_milestone=True,
    )
    rows = (
        items.filter(pk__in=[_uuid(id) for id in ids])
        .order_by("pk")
        .annotate(milestone=Exists(milestone))
        .values_list("pk", "writable", "milestone")
    )
    found = {id: writable for id, writable, _ in rows}
    milestones = [id for id, _, marked in rows if marked]
    edges = list(_edges(Q(issue_id__in=found) | Q(related_issue_id__in=found))) if found else []
    neighbors = {id for edge in edges for id in (edge.source, edge.target)} - found.keys()
    visible = set(found) | set(items.filter(pk__in=neighbors).values_list("pk", flat=True))
    return {
        "visible": list(found),
        "writable": [id for id, writable in found.items() if writable],
        **({"milestones": milestones} if milestones else {}),
        "edges": [edge.show(visible) for edge in edges],
    }


def _activity(user, item, build, data, *, before=None, other=None):
    """Build both sides of a native relation activity, or date changes, within the same transaction."""
    events = []
    build(
        requested_data=json.dumps(data, cls=DjangoJSONEncoder),
        current_instance=json.dumps(before, cls=DjangoJSONEncoder) if before is not None else None,
        issue_id=item.pk,
        project_id=item.project_id,
        workspace_id=item.workspace_id,
        actor_id=user.id,
        epoch=int(timezone.now().timestamp()),
        issue_activities=events,
    )
    for event in events:
        if other and str(event.issue_id) == str(other.pk):
            event.project_id = other.project_id
        event.save()


def _guard_cycle(source, target):
    # A path through a private item counts too. Inspect only IDs and never return the path.
    seen, pending = set(), {target}
    while pending:
        if source in pending:
            raise _conflict("cycle")
        seen.update(pending)
        children = IssueRelation.objects.filter(
            related_issue_id__in=pending, relation_type=BLOCK, issue__deleted_at=None
        ).values_list("issue_id", flat=True)
        pending = set(children) - seen


@transaction.atomic
def link(user, data, *, remove=False):
    source, target = _uuid(data.get("from")), _uuid(data.get("to"))
    kind, delay = data.get("type", FS), data.get("delay", 0)
    if kind not in Dependency.Kind.values or type(delay) is not int or not 0 <= delay <= MAX_DELAY:
        raise _invalid()
    if source == target:
        raise _conflict("cycle")
    found = required(_for_update(user), [source, target])
    predecessor, successor = found[source], found[target]
    if predecessor.workspace_id != successor.workspace_id:
        raise NotFound()
    pair = IssueRelation.objects.filter(issue=successor, related_issue=predecessor)
    if remove:
        edge = next(_edges(Q(issue=successor, related_issue=predecessor)), None)
        if not edge:
            raise NotFound()
        if ("type" in data and edge.kind != kind) or ("delay" in data and edge.delay != delay):
            raise _conflict("stale")
        pair.filter(relation_type=BLOCK).delete()
        build, body = delete_issue_relation_activity, {"related_issue": source}
    else:
        if pair.exists():
            raise _conflict("duplicate")
        _guard_cycle(source, target)
        edge = Edge(source, target, kind, delay)
        try:
            relation = IssueRelation.objects.create(
                issue=successor,
                related_issue=predecessor,
                project_id=successor.project_id,
                workspace_id=successor.workspace_id,
                relation_type=BLOCK,
                created_by=user,
                updated_by=user,
            )
        except IntegrityError:
            raise _conflict("duplicate") from None
        if kind != FS or delay:
            Dependency.objects.create(relation=relation, kind=kind, delay=delay)
        build, body = create_issue_relation_activity, {"issues": [source]}
    _activity(user, successor, build, {"relation_type": BLOCK, **body}, other=predecessor)
    return {"edge": edge.show(found)}


class Dates(NamedTuple):
    start_date: date | None
    target_date: date | None

    def endpoint(self, letter):
        # A single dated end is a one-day bar. Moving it must not fill in the missing date.
        return (self.start_date or self.target_date) if letter == "S" else (self.target_date or self.start_date)

    def later(self, days):
        delta = timedelta(days=days)
        return Dates(*(day + delta if day else None for day in self))


def _dates(data):
    if not isinstance(data, dict):
        raise _invalid()
    try:
        raw = [data[name] for name in Dates._fields]
        result = Dates(*(date.fromisoformat(value) if value is not None else None for value in raw))
    except (KeyError, ValueError, TypeError):
        raise _invalid() from None
    if any(day and day.isoformat() != value for day, value in zip(result, raw)):
        raise _invalid()
    if all(result) and result.start_date > result.target_date:
        raise _invalid()
    return result


def _current(item):
    return Dates(item.start_date, item.target_date)


def _successors(items, root):
    """Only a visible, editable successor with dates can carry a move further."""
    found, frontier, incoming = {root.pk: root}, {root.pk}, defaultdict(list)
    while frontier:
        links = list(_edges(Q(related_issue_id__in=frontier)))
        wanted = {edge.target for edge in links} - found.keys()
        rows = items.filter(pk__in=wanted, writable=True).order_by("pk")
        following = {item.pk: item for item in rows if any(_current(item))}
        found.update(following)
        for edge in links:
            if edge.target in found:
                incoming[edge.target].append(edge)
        frontier = set(following)
    return found, incoming


def _proposal(items, root, dates):
    found, incoming = _successors(items, root)
    parents = {target: {edge.source for edge in links} for target, links in incoming.items()}
    changes = {root.pk: dates}
    try:
        for id in TopologicalSorter(parents).static_order():
            current = _current(found[id])
            shift = 0
            for edge in incoming[id]:
                if edge.source not in changes:
                    continue
                anchor = changes[edge.source].endpoint(edge.kind[0])
                previous = _current(found[edge.source]).endpoint(edge.kind[0])
                end = current.endpoint(edge.kind[1])
                if not anchor or not end or (previous and anchor <= previous):
                    continue
                # Dates include the last day of work. A finish-to-start successor begins on the next day.
                shift = max(shift, (anchor - end).days + edge.delay + (edge.kind == FS))
            if shift:
                changes[id] = current.later(shift)
    except CycleError:
        raise _conflict("cycle") from None
    except OverflowError:
        raise _invalid() from None
    return found, changes


def _confirmation(user, found, changes):
    # A previously accepted plan cannot move a different set of tasks or overwrite later edits.
    snapshot = [(id, _current(found[id]), changes[id]) for id in sorted(changes)]
    text = json.dumps([user.id, snapshot], cls=DjangoJSONEncoder)
    return signing.Signer(salt="projectzero.timeline").signature(text)


def _save(user, item, dates):
    before = _current(item)
    if before == dates:
        return
    data = {key: day.isoformat() if day else None for key, day in dates._asdict().items()}
    serializer = IssueCreateSerializer(item, data=data, partial=True, context={"project_id": item.project_id})
    serializer.is_valid(raise_exception=True)
    serializer.save()
    _activity(user, item, update_issue_activity, data, before=before._asdict())


@transaction.atomic
def move(user, data, *, preview):
    id = _uuid(data.get("id"))
    dates, previous = _dates(data), _dates(data.get("previous"))
    token = data.get("cascade")
    if token is not None and (not isinstance(token, str) or not token or preview):
        raise _invalid()
    # A preview is a read. Recompute its complete proposal under locks when confirming it.
    if token:
        items = _for_update(user)
    else:
        items = items_of(user)
        if not preview:
            items = items.select_for_update(of=("self",))
    found = required(items, [id])
    root = found[id]
    if _current(root) != previous:
        raise _conflict("stale")
    changes = {id: dates}
    confirmation = None
    if preview or token:
        found, changes = _proposal(items, root, dates)
        if len(changes) > 1:
            confirmation = _confirmation(user, found, changes)
        if token and (not confirmation or not constant_time_compare(confirmation, token)):
            raise _conflict("stale")
    if not preview:
        for key, planned in changes.items():
            _save(user, found[key], planned)
    return {
        "changes": [{"id": key, "name": found[key].name, **planned._asdict()} for key, planned in changes.items()],
        "cascade": confirmation if preview else None,
    }
