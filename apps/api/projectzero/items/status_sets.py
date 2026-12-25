# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


"""The single writer for shared statuses and their per-project Plane copies."""

import json
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.text import slugify

from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_STRUCTURE_MANAGE,
    ORGANIZATION,
    ORG_SETTINGS_MANAGE,
    PROJECT,
    PROJECT_MANAGE,
    PROJECT_READ,
)
from projectzero.items.second_name_models import SecondName
from projectzero.items.status_models import GROUPS, ProjectStatusSet, StateLink, Status, StatusSet
from projectzero.org import access
from projectzero.org.access import places
from projectzero.org.models import ProjectPlace
from plane.bgtasks.issue_activities_task import track_state
from plane.db.models import DEFAULT_STATES, DraftIssue, Issue, IssueActivity, Project, State

FINISHED = ("completed", "cancelled")
RIGHTS = {ORGANIZATION: ORG_SETTINGS_MANAGE, DEPARTMENT: DEPT_STRUCTURE_MANAGE, PROJECT: PROJECT_MANAGE}
ARABIC = dict(zip(GROUPS, ("الأعمال المتراكمة", "للتنفيذ", "قيد التنفيذ", "متوقف", "مكتمل", "ملغى"), strict=True))


def is_finished(state):
    return bool(state and state.group in FINISHED)


def group(state):
    return state.pz_status.status.group if hasattr(state, "pz_status") else state.group


def group_column():
    """The six-group column for list, dashboard, formula and assistant queries."""
    return Coalesce("state__pz_status__status__group", "state__group")


def group_filter(groups):
    """Use the link only to distinguish Blocked from Plane's other started states."""
    groups = set(groups)
    result = Q(state__group__in=groups - {"blocked"})
    blocked = Q(state__pz_status__status__group="blocked")
    if "blocked" in groups:
        return result | blocked
    return result & ~blocked if "started" in groups else result


def _invalid(code):
    raise Invalid(code, message_key=f"status_sets.{code}")


def _conflict(code, **details):
    raise Conflict(code, details, message_key=f"status_sets.{code}")


def _name(item):
    return i18n.label(item.name_en, item.name_ar, i18n.current_locale())


def identity(item):
    return {"id": item.pk, "label": _name(item)}


def _named(item):
    return identity(item) | {"name": {"en": item.name_en, "ar": item.name_ar}}


def _place(collection):
    return {collection.scope_type: collection.department_id or collection.project_id or True}


def scope(collection):
    spot = places.key(_place(collection))
    return {
        "kind": spot[0],
        "id": None if spot[0] == ORGANIZATION else spot[1],
        "label": places.names([spot], i18n.current_locale()).get(spot, ""),
    }


def can_change(user_id, collection):
    return access.can(user_id, RIGHTS[collection.scope_type], _place(collection))


def _check(user_id, place):
    if places.key(place)[0] not in RIGHTS:
        raise Invalid()
    if PROJECT in place and not access.can(user_id, PROJECT_READ, place):
        raise NotFound()
    if DEPARTMENT in place and not access.permissions(user_id, place):
        raise NotFound()


def _counts(statuses, project_id=None, *, projects=None):
    rows = Issue.objects.filter(state__pz_status__status__in=statuses)
    if projects is not None:
        rows = rows.filter(project__in=projects)
    if project_id:
        rows = rows.filter(project_id=project_id)
    return dict(rows.values_list("state__pz_status__status_id").annotate(items=Count("pk")).order_by())


def report(user_id, collection):
    may = can_change(user_id, collection)
    statuses = list(collection.statuses.all())
    # Only administrators of this definition need the full impact of changing it. Other readers
    # must not learn about work in sibling projects through a set that both projects use.
    projects = None if may else access.readable(user_id)[0]
    counts = _counts(statuses, projects=projects)
    users = collection.users_of_set.all()
    if projects is not None:
        users = users.filter(project__in=projects)
    return _named(collection) | {
        "scope": scope(collection),
        "is_standard": collection.is_standard,
        "used_by": users.count(),
        "can": (["change"] if collection.is_standard else ["change", "delete"]) if may else [],
        "statuses": [
            _named(s) | {"group": s.group, "color": s.color, "default": s.is_default, "items": counts.get(s.id, 0)}
            for s in statuses
        ],
    }


def _department(project_id):
    return ProjectPlace.objects.filter(project_id=project_id).values_list("department_id", flat=True).first()


def _offered(department_id=None, project_id=None):
    where = Q(scope_type=ORGANIZATION)
    if department_id:
        where |= Q(department_id=department_id)
    if project_id:
        where |= Q(project_id=project_id)
    return StatusSet.objects.filter(where)


def offered(user_id, place):
    _check(user_id, place)
    standard()
    project_id = place.get(PROJECT)
    department_id = _department(project_id) if project_id else place.get(DEPARTMENT)
    rows = _offered(department_id, project_id).order_by("-is_standard", "name_en", "id")
    rank = {PROJECT: 0, DEPARTMENT: 1, ORGANIZATION: 2}
    return [report(user_id, row) for row in sorted(rows, key=lambda row: rank[row.scope_type])]


def _initial(collection):
    defaults = {s["group"]: s for s in DEFAULT_STATES}
    defaults["blocked"] = {"name": "Blocked", "color": "#DC2626", "sequence": 40000}
    Status.objects.bulk_create(
        Status(
            set=collection,
            group=g,
            name_en=defaults[g]["name"],
            name_ar=ARABIC[g],
            color=defaults[g]["color"],
            is_default=defaults[g].get("default", False),
            sort_order=defaults[g]["sequence"],
        )
        for g in GROUPS
    )


@transaction.atomic
def standard(department_id=None):
    if department_id:
        local = StatusSet.objects.filter(is_standard=True, department_id=department_id).first()
        if local:
            return local
    # Also supports a fresh database after a flush, when the data migration has already run.
    collection, made = StatusSet.objects.get_or_create(
        scope_type=ORGANIZATION, is_standard=True, defaults={"name_en": "Standard", "name_ar": "المجموعة القياسية"}
    )
    if made:
        _initial(collection)
    return collection


def lock(set_id, user_id=None):
    found = StatusSet.objects.select_for_update().filter(pk=set_id).first()
    if not found:
        raise NotFound()
    if user_id:
        _check(user_id, _place(found))
        if not can_change(user_id, found):
            raise Refused()
    return found


def _standard(collection, value):
    if collection.scope_type != DEPARTMENT:
        if value != collection.is_standard:
            raise Invalid()
        return
    if value:
        StatusSet.objects.filter(department_id=collection.department_id).exclude(pk=collection.pk).update(
            is_standard=False
        )
    collection.is_standard = value


def _rename(item, name):
    item.name_en, item.name_ar = name.get("en", ""), name.get("ar", "")
    if not item.name_en and not item.name_ar:
        raise Invalid()


@transaction.atomic
def create(user_id, place, name, copy_of=None, is_standard=False):
    kind, _ = places.key(place)
    _check(user_id, place)
    if kind == PROJECT or not access.can(user_id, RIGHTS[kind], place):
        raise Refused()
    row = StatusSet(scope_type=kind, department_id=place.get(DEPARTMENT))
    _rename(row, name)
    _standard(row, is_standard)
    row.save()
    if copy_of:
        source = _offered(row.department_id).select_for_update().filter(pk=copy_of).first()
        if not source:
            raise NotFound()
        Status.objects.bulk_create(
            Status(
                set=row,
                name_en=s.name_en,
                name_ar=s.name_ar,
                color=s.color,
                group=s.group,
                is_default=s.is_default,
                sort_order=s.sort_order,
            )
            for s in source.statuses.all()
        )
    else:
        _initial(row)
    return row


def edit(collection, *, name=None, is_standard=None):
    if name is not None:
        _rename(collection, name)
    if is_standard is not None:
        _standard(collection, is_standard)
    collection.save()


def remove(user_id, collection):
    used = collection.users_of_set.values("project_id")
    if used.exists():
        projects, _ = access.readable(user_id)
        shown = [{"id": p.id, "label": p.name} for p in projects.filter(pk__in=used).order_by("name")]
        _conflict("set_in_use", projects=shown, others=used.count() - len(shown))
    if collection.is_standard:
        _invalid("standard_set")
    collection.delete()


def _columns(status):
    name = status.name_en or status.name_ar
    return {
        "name": name,
        "slug": slugify(name)[:100],
        "group": "started" if status.group == "blocked" else status.group,
        "color": status.color,
        "default": status.is_default,
        "sequence": status.sort_order,
    }


def _arabic(pairs):
    SecondName.objects.bulk_create(
        SecondName(kind="state", thing_id=state.pk, name_ar=status.name_ar)
        for status, state in pairs
        if status.name_ar and status.name_en
    )


def _copies(actor, projects, statuses):
    pairs = [
        (s, State(project_id=project.id, workspace_id=project.workspace_id, created_by=actor, **_columns(s)))
        for project in projects
        for s in statuses
    ]
    State.objects.bulk_create(state for _, state in pairs)
    StateLink.objects.bulk_create(StateLink(state=state, status=s) for s, state in pairs)
    _arabic(pairs)
    return {s.id: state for s, state in pairs}


def _states(status):
    return State.objects.filter(pz_status__status=status)


def _validate(collection, status, old_group):
    others = collection.statuses.exclude(pk=status.pk)
    for language in ("en", "ar"):
        name = getattr(status, "name_" + language)
        if name and others.filter(**{f"name_{language}__iexact": name}).exists():
            _invalid("duplicate_name")
    primary = status.name_en or status.name_ar
    if (
        primary.casefold() == "triage"
        or others.filter(Q(name_en__iexact=primary) | Q(name_en="", name_ar__iexact=primary)).exists()
    ):
        _invalid("duplicate_name")
    if (
        old_group in ("unstarted", "completed")
        and status.group != old_group
        and not others.filter(group=old_group).exists()
    ):
        _invalid("set_needs_todo_and_done")


def member(collection, status_id):
    status = collection.statuses.filter(pk=status_id).first()
    if status is None:
        raise NotFound()
    return status


def change(actor, collection, data, status_id=None):
    """The caller holds the set lock. Write each changed column across all copies at once."""
    current = member(collection, status_id) if status_id else Status(set=collection)
    was = current.group
    if "name" in data:
        _rename(current, data["name"])
    if not status_id:
        last = collection.statuses.order_by("-sort_order").first()
        current.sort_order = (last.sort_order if last else 0) + 10000
        current.is_default = not last
    for key in ("color", "group", "sort_order"):
        if key in data:
            setattr(current, key, data[key])
    _validate(collection, current, was)
    if data.get("default"):
        collection.statuses.filter(is_default=True).update(is_default=False)
        State.objects.filter(pz_status__status__set=collection, default=True).update(default=False)
        current.is_default = True
    current.save()
    if not status_id:
        projects = Project.all_objects.filter(id__in=collection.users_of_set.values("project_id"))
        _copies(actor, projects, [current])
    else:
        states = _states(current)
        states.update(**_columns(current), updated_by=actor, updated_at=timezone.now())
        if "name" in data:
            SecondName.objects.filter(kind="state", thing_id__in=states.values("id")).delete()
            _arabic((current, state) for state in states)
        if "completed" in (was, current.group) and was != current.group:
            Issue.all_objects.filter(state__in=states).update(
                completed_at=timezone.now() if current.group == "completed" else None
            )
    return current


def order(collection, ids):
    statuses = {status.id: status for status in collection.statuses.all()}
    if len(ids) != len(statuses) or set(ids) != statuses.keys():
        raise Invalid()
    for index, pk in enumerate(ids, 1):
        statuses[pk].sort_order = index * 10000
        _states(statuses[pk]).update(sequence=index * 10000)
    Status.objects.bulk_update(statuses.values(), ["sort_order"])


def _transfer(actor, before, after):
    """Use Plane's activity builder while both names are available, including for restored items."""
    now = timezone.now()
    history = []
    affected = Issue.all_objects.filter(state=before, project_id=before.project_id)
    for issue_id in affected.select_for_update().values_list("id", flat=True):
        track_state(
            {"state": str(after.id)},
            {"state": str(before.id)},
            issue_id,
            before.project_id,
            before.workspace_id,
            actor.id,
            history,
            now.timestamp(),
        )
        history[-1].old_value = before.name
        history[-1].old_identifier = before.id
    IssueActivity.objects.bulk_create(history)
    fields = {"state": after, "updated_at": now, "updated_by": actor}
    if after.group != "completed" or before.group != "completed":
        fields["completed_at"] = now if after.group == "completed" else None
    affected.update(**fields)
    DraftIssue.objects.filter(state=before, project_id=before.project_id).update(state=after)


def delete_status(actor, collection, status_id, move_to=None):
    status = member(collection, status_id)
    if (
        status.group in ("unstarted", "completed")
        and not collection.statuses.exclude(pk=status_id).filter(group=status.group).exists()
    ):
        _invalid("set_needs_todo_and_done")
    if move_to == status.id:
        raise Invalid()
    target = member(collection, move_to) if move_to else None
    states = list(_states(status).select_for_update())
    count = Issue.objects.filter(state__in=states).count()
    if count and not target:
        _conflict("status_in_use", items=count)
    target = target or collection.statuses.exclude(pk=status.id).order_by("-is_default", "sort_order").first()
    if not target:
        _invalid("set_needs_todo_and_done")
    destinations = {s.project_id: s for s in _states(target)}
    for old in states:
        _transfer(actor, old, destinations[old.project_id])
    if status.is_default:
        target.is_default = True
        target.save()
        _states(target).update(default=True)
    _states(status).update(deleted_at=timezone.now())
    StateLink.objects.filter(status=status).delete()
    status.delete()


def adopt(project, *, template=()):
    """Link an imported or templated project to its original statuses, without changing its work items."""
    local = StatusSet.objects.create(scope_type=PROJECT, project=project, name_en=project.name)
    ProjectStatusSet.objects.create(project=project, set=local)
    states = list(State.objects.filter(project=project, is_triage=False))
    names = dict(
        SecondName.objects.filter(kind="state", thing_id__in=[s.id for s in states]).values_list("thing_id", "name_ar")
    )
    blocked = {s["name"].strip() for s in template if s["group"] == "blocked"}
    statuses = Status.objects.bulk_create(
        Status(
            set=local,
            name_en=s.name,
            name_ar=names.get(s.id, ""),
            group="blocked" if s.name in blocked else s.group,
            color=s.color,
            sort_order=s.sequence,
            is_default=s.default,
        )
        for s in states
    )
    StateLink.objects.bulk_create(StateLink(state=s, status=item) for s, item in zip(states, statuses, strict=True))
    return local


def initialize(actor, project, department_id, requested=None):
    if requested:
        collection = _offered(department_id).select_for_update().filter(pk=requested).first()
        if not collection:
            raise NotFound()
    else:
        collection = lock(standard(department_id).id)
    ProjectStatusSet.objects.create(project=project, set=collection)
    _copies(actor, [project], collection.statuses.all())
    triage = next(s for s in DEFAULT_STATES if s["group"] == "triage")
    State.objects.bulk_create([State(**triage, project=project, workspace_id=project.workspace_id, created_by=actor)])


def current(user_id, project_id, *, writing=False):
    _check(user_id, {PROJECT: project_id})
    if writing and not access.can(user_id, PROJECT_MANAGE, {PROJECT: project_id}):
        raise Refused()
    held = ProjectStatusSet.objects.filter(project_id=project_id).select_related("set").first()
    if held:
        return held.set
    # Some imports bypass project creation. Serialize first attachment exactly as the migration does.
    with transaction.atomic():
        project = places.projects().select_for_update().get(pk=project_id)
        held = ProjectStatusSet.objects.filter(project=project).select_related("set").first()
        return held.set if held else adopt(project)


def _mapped(status):
    return identity(status) | {"group": status.group}


def _match(status, destinations):
    name = next(
        (
            s
            for s in destinations
            if (s.name_en and s.name_en.casefold() == status.name_en.casefold())
            or (s.name_ar and s.name_ar.casefold() == status.name_ar.casefold())
        ),
        None,
    )
    if name:
        return name
    same = [s for s in destinations if s.group == status.group]
    return next((s for s in same if s.is_default), same[0] if same else None)


def preview(user_id, project_id, origin, destination):
    statuses = list(origin.statuses.all())
    destinations = list(destination.statuses.all())
    counts = _counts(statuses, project_id)
    rows = []
    for status in statuses:
        match = _match(status, destinations)
        rows.append(
            {"from": _mapped(status), "to": _mapped(match) if match else None, "items": counts.get(status.id, 0)}
        )
    data = [
        user_id,
        project_id,
        origin.id,
        destination.id,
        rows,
        [(s.id, s.name_en, s.name_ar, s.group, s.is_default, s.color) for s in statuses + destinations],
    ]
    token = salted_hmac(
        "projectzero.status-set", json.dumps(data, default=str, sort_keys=True), algorithm="sha256"
    ).hexdigest()
    return {"token": token, "map": rows}


def destination(project_id, set_id):
    target = _offered(_department(project_id), project_id).filter(pk=set_id).first()
    if not target:
        raise NotFound()
    return target


@transaction.atomic
def switch(actor, project_id, destination, token, mapping, *, moving=False):
    project = places.projects().select_for_update().get(pk=project_id)
    if not moving:
        current(actor.id, project_id, writing=True)
    held = ProjectStatusSet.objects.select_for_update().get(project=project)
    sets = {
        s.id: s
        for s in StatusSet.objects.select_for_update().filter(pk__in=[held.set_id, destination.pk]).order_by("pk")
    }
    origin, target = sets[held.set_id], sets.get(destination.pk)
    if not target:
        raise NotFound()
    if origin.pk == target.pk:
        return origin
    old = list(StateLink.objects.filter(state__project=project).select_related("state").select_for_update())
    review = preview(actor.id, project_id, origin, target)
    if not constant_time_compare(review["token"], token):
        _conflict("preview_changed", **review)
    try:
        chosen = {UUID(str(k)): UUID(str(v)) for k, v in mapping.items()}
    except (ValueError, AttributeError):
        raise Invalid() from None
    statuses = list(target.statuses.all())
    if chosen.keys() != {row.status_id for row in old} or set(chosen.values()) - {s.id for s in statuses}:
        _invalid("missing_mapping")
    # Release the unique live names before making the new states. History retains the old names and IDs.
    State.objects.filter(pk__in=[s.state_id for s in old]).update(deleted_at=timezone.now())
    new = _copies(actor, [project], statuses)
    for row in old:
        _transfer(actor, row.state, new[chosen[row.status_id]])
    StateLink.objects.filter(pk__in=[s.state_id for s in old]).delete()
    held.set = target
    held.save()
    return target


def moving(user_id, thing, department_id):
    """Only shared sets follow a department change. Never disclose a closed project via its parent folder."""
    kind, pk = thing
    if kind == PROJECT:
        projects = [pk]
    elif kind == "folder":
        projects = ProjectPlace.objects.filter(folder_id=pk).values("project_id")
    else:
        return None
    linked = ProjectStatusSet.objects.filter(project_id__in=projects).exclude(set__scope_type=PROJECT)
    if not linked.exists():
        return None
    target = standard(department_id)
    rows, tokens = [], {}
    for held in linked.exclude(set=target).select_related("set", "project").order_by("project_id"):
        if not access.can(user_id, PROJECT_READ, {PROJECT: held.project_id}):
            raise Refused()
        plan = preview(user_id, held.project_id, held.set, target)
        project = {"id": held.project_id, "label": held.project.name}
        rows.extend({"project": project, **row} for row in plan["map"])
        tokens[str(held.project_id)] = plan["token"]
    if not tokens:
        return None
    return {
        "set": identity(target),
        "options": [_mapped(s) for s in target.statuses.all()],
        "map": rows,
        "tokens": tokens,
    }


def apply_move(actor, review, mapping):
    target = StatusSet.objects.get(id=review["set"]["id"])
    for project, token in review["tokens"].items():
        selected = {
            str(row["from"]["id"]): row["to"]["id"]
            for row in review["map"]
            if str(row["project"]["id"]) == project and row["to"]
        }
        selected.update(mapping.get(project, {}))
        switch(actor, UUID(project), target, token, selected, moving=True)
