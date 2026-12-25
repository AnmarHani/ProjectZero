# SPDX-License-Identifier: AGPL-3.0-only

"""What a department calls the steps of the work on its requests, from Open onward. Every status means one of the
standard ones to the rules, and each of those keeps the one that every department has, whatever it is called."""

from django.utils import timezone

from projectzero.core import audit, i18n
from projectzero.core.errors import Conflict, Invalid
from projectzero.org.models import Department
from projectzero.req.models import Request, Status
from projectzero.req.queues import COLORS, GROUPS
from projectzero.req.service.base import set_status
from projectzero.req.service.lifecycle import WORKING
from plane.db.models import State

MOST = 30
audit.register_action("department.request_statuses", "department", keys=("statuses",))


def of(department_id):
    """In their order. Those before Open and after Resolved follow from what people decide and stay as they are."""
    return (
        Status.objects.filter(department=department_id, standard__in=WORKING)
        .select_related("state")
        .order_by("position")
    )


def save(ch, department, wanted, moves):
    """`wanted` is the whole list in order, `[{"id", "standard", "name": {"en", "ar"}}]`, without an ID for a new one.
    One that is left out is deleted. `moves` says which status its requests get, `{deleted: kept}`. Without a word they
    get the standard one, and never one that means something else."""
    Department.objects.select_for_update().get(id=department.id)  # Two who change the list take turns.
    there = {row.id: row for row in of(department.id)}
    kept = {one["id"] for one in wanted if one["id"]}
    gone = [row for id, row in there.items() if id not in kept]
    if not kept <= there.keys():
        raise Conflict("statuses_changed", message_key="request_statuses.changed")
    if any(row.is_system for row in gone):
        raise Conflict("standard_status", message_key="request_statuses.standard")
    if len(wanted) > MOST:
        raise Invalid("too_many", {"most": MOST}, message_key="request_statuses.too_many")
    others = Status.objects.filter(department=department.id).exclude(standard__in=WORKING)
    _check_names([one["name"] for one in wanted], others)

    before = _names(there.values())
    _give_back(ch.actor, gone, {old: there.get(new) for old, new in moves.items() if new in kept})
    renamed = [one["id"] for one in wanted if one["id"] and _plane_name(one["name"]) != there[one["id"]].state.name]
    for id in renamed:  # Plane allows each name once, and two may change places.
        State.all_state_objects.filter(pk=there[id].state_id).update(name=str(id))
    first = min(row.position for row in there.values())
    rows = []
    for position, one in enumerate(wanted, first):
        row = there.get(one["id"]) or Status(department=department, standard=one["standard"])
        row.name_en, row.name_ar, row.position = one["name"]["en"], one["name"]["ar"], position
        if row._state.adding:
            row.state = _state(department, row.standard, _plane_name(one["name"]))
        elif row.id in renamed:
            State.all_state_objects.filter(pk=row.state_id).update(name=_plane_name(one["name"]))
        row.save()
        rows.append(row)
    for position, row in enumerate(others.filter(position__gte=first).order_by("position"), first + len(rows)):
        Status.objects.filter(pk=row.pk).update(position=position)
    if before != (after := _names(rows)):
        ch.audit(
            "department.request_statuses",
            target_id=department.id,
            department_id=department.id,
            before={"statuses": before},
            after={"statuses": after},
        )


def _check_names(names, others):
    taken = {language: {getattr(row, f"name_{language}").casefold() for row in others} for language in ("en", "ar")}
    for name in names:
        if not name["en"] and not name["ar"]:
            raise Invalid("no_name", message_key="request_statuses.no_name")
        for language, found in taken.items():
            if name[language] and name[language].casefold() in found:
                raise Invalid("name_twice", message_key="request_statuses.name_twice")
            found.add(name[language].casefold())


def _give_back(actor, gone, targets):
    for old in gone:
        to = targets.get(old.id)
        if to is None or to.standard != old.standard:
            to = Status.objects.get(department=old.department_id, standard=old.standard, is_system=True)
        # Whoever changes a request keeps it locked, so none gets a status that is about to go.
        requests = Request.objects.system("give the requests of a deleted status another one")
        for request in requests.filter(status=old).select_for_update(of=("self",)):
            set_status(request, old.standard, actor, to)
        old.delete()
        State.all_state_objects.filter(pk=old.state_id).update(deleted_at=timezone.now())


def _state(department, standard, name):
    group = GROUPS[standard]
    project = department.queue_project
    state = State(project=project, workspace_id=project.workspace_id, name=name, color=COLORS[group], group=group)
    state.save(created_by_id=project.created_by_id)
    return state


def _plane_name(name):
    return name["en"] or name["ar"]


def _names(rows):
    return [i18n.label(row.name_en, row.name_ar, "en") for row in rows]
