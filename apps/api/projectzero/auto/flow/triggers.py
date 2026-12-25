# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What starts a flow. Whether it is for the author to see is asked when the run begins, not when something happens."""

from datetime import timedelta
from uuid import UUID

from django.db.models import Exists, Q

from projectzero.auto import dates, events, kinds
from projectzero.auto.events import project_items
from projectzero.auto.flow import check, data, run, scope, steps, values
from projectzero.auto.flow.graph import Graph
from projectzero.auto.flow.steps import ABOVE_PROJECTS, Field
from projectzero.auto.flow.tasks import SAMPLE_TASK
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule
from projectzero.auto.registry import Bad
from projectzero.core import i18n, zones
from projectzero.core.errors import Invalid
from projectzero.core.permissions import DEPARTMENT, PROJECT
from projectzero.items import second_names, status_sets, values as item_values
from projectzero.org.access import places
from plane.db.models import State, User

# What `events` calls a change of a task.
CHANGES = {"created": "task_created", "status_changed": "task_status_changed", "field_changed": "task_field_changed"}
WHERE = Field("where", "where", required=True, default={"everywhere": True}, places=ABOVE_PROJECTS)
SAMPLE_PERSON = SAMPLE_TASK["creator"]
SAMPLE_STATUS = SAMPLE_TASK["status"]


# Finding the flows of an event.


def live(*kinds_):
    wanted = Q()
    for kind in kinds_:
        wanted |= Q(starts__contains=[kind])
    return Rule.objects.filter(wanted, state="on", live__isnull=False).select_related("live", "author").order_by("id")


def live_at(kind, spot):
    """The flows with this trigger whose place holds the project or department `(kind, id)`."""
    rows = live(kind)
    # Most changes start nothing, so the places are looked up only when something waits.
    if not rows.exists() or not (above := places.tree().chain(spot)):
        return []
    project, departments = ([id for level, id in above if level == wanted] for wanted in (PROJECT, DEPARTMENT))
    whole = Q(project=None, department=None)
    return rows.filter(Q(project__in=project) | Q(department__in=departments) | whole)


def nodes(rule, kind):
    """The triggers of this kind in the live version, as `(id, settings)`."""
    graph = Graph(rule.live.graph)
    for id in graph.starts():
        if graph.nodes[id]["kind"] == kind:
            yield id, steps.params_of(graph.specs[id], graph.nodes[id], rule.place)


def fire(kind, spot, issue_id, detail, *, chain=None, occasion=None, since=None):
    """Something happened: begin a run of every flow that waits for it."""
    spec = steps.get(kind)
    for rule in live_at(kind, spot):
        if since and rule.updated_at > since:
            continue
        for id, params in nodes(rule, kind):
            if scope.covers(params.get("where"), spot) and spec.matches(params, detail):
                once = f"{occasion}:{id}" if occasion else None
                about = {"event": detail, "issue_id": issue_id, "occasion": once, "chain": chain}
                run.begin(rule.live, id, source="event", author=rule.author, **about)


def chain_here():
    """The chain of the automation that is changing something right now, or None for a person."""
    return events._next.get()


def task_changed(kind, project_id, issue_id, detail, **more):
    if kind == "status_changed":
        states = State.objects.select_related("pz_status__status").in_bulk(list(filter(None, detail.values())))
        groups = {str(id): status_sets.group(state) for id, state in states.items()}
        detail = {**detail, "groups": {key: groups.get(id) for key, id in detail.items()}}
    fire(CHANGES[kind], (PROJECT, project_id), issue_id, detail, **more)


# What a run gets to read.


def _task(ctx, more=None):
    """The task of the run with what else the trigger gives, or None when the flow does not reach it."""
    task = data.task(ctx.author, ctx.run.issue_id)
    if not task or UUID(task["project"]["id"]) not in scope.projects(ctx.author.id, ctx.place):
        return None
    return {"task": task, **(more or {})}


def _by(ctx, field="updated_by"):
    row = project_items().filter(id=ctx.run.issue_id).select_related(field).first()
    return row and data.person(getattr(row, field))


def _status(ctx, id):
    state = State.objects.select_related("pz_status__status").filter(id=id).first() if id else None
    if not state:
        return None
    name = i18n.state_name(state.name, second_names.read("state", [state.id]).get(state.id), ctx.locale)
    return {"id": str(state.id), "name": name, "group": status_sets.group(state)}


def _load_status(ctx, event):
    found = _task(ctx)
    if not found:
        return None
    # A test has no change, so nothing changed.
    before, after = (_status(ctx, event.get(key)) or found["task"]["status"] for key in ("from", "to"))
    return {**found, "from": before, "to": after, "by": _by(ctx)}


def sees(user_id, place, key):
    """Whether a flow of this person may still be about the field. They may have lost it since they published."""
    return not key.startswith(kinds.PREFIX) or key.removeprefix(kinds.PREFIX) in scope.fields(user_id, place)


def _load_field(ctx, event):
    key = ctx.node["params"].get("key")
    if key and not sees(ctx.author.id, ctx.place, key):
        return None
    return _task(ctx, {"key": key, "by": _by(ctx)})


def _status_fits(params, detail):
    def fits(edge):
        wanted = params.get(edge)
        return not wanted or detail.get(edge) in wanted or f"{check.GROUP}{detail['groups'].get(edge)}" in wanted

    return fits("from") and fits("to")


steps.register_trigger(
    "task_created",
    icon="square-plus",
    fields=(WHERE,),
    about="task",
    load=lambda ctx, event: _task(ctx, {"by": _by(ctx, "created_by")}),
    sample={"task": SAMPLE_TASK, "by": SAMPLE_PERSON},
)
steps.register_trigger(
    "task_status_changed",
    icon="circle-dot",
    fields=(WHERE, Field("from", "statuses"), Field("to", "statuses")),
    about="task",
    load=_load_status,
    matches=_status_fits,
    sample={"task": SAMPLE_TASK, "from": SAMPLE_STATUS, "to": SAMPLE_STATUS, "by": SAMPLE_PERSON},
)
steps.register_trigger(
    "task_field_changed",
    icon="pencil",
    fields=(
        WHERE,
        Field("key", "field", required=True, options=(*sorted(kinds.BUILTIN), "assignees", "labels")),
    ),
    about="task",
    load=_load_field,
    matches=lambda params, detail: params["key"] == detail["key"],
    sample={"task": SAMPLE_TASK, "key": "priority", "by": SAMPLE_PERSON},
)


# Dates.


def _date_check(place, user_id, params):
    key = params["key"]
    if key not in kinds.DATES and scope.fields(user_id, place)[key.removeprefix(kinds.PREFIX)].type != "date":
        raise Bad("not_a_date_field", "key")


DATE_FIELDS = (
    Field("key", "field", required=True, default="target_date", options=("target_date", "start_date")),
    Field("days", "number", required=True, default=0, least=-30, most=30),
    Field("hour", "number", required=True, default=9, least=0, most=23),
)


def day_for(params, now):
    """The day that a date must fall on for the trigger to start now, or None before its hour."""
    return None if params["hour"] > now.hour else now.date() - timedelta(days=int(params["days"]))


def due_tasks(author_id, place, params, now):
    """The open tasks whose date is reached. The person must still see the field, or nothing is due."""
    day = day_for(params, now)
    if day is None:
        return project_items().none()
    where = [id for id in scope.projects(author_id, place) if scope.covers(params.get("where"), (PROJECT, id))]
    rows = project_items().filter(project__in=where, completed_at=None).exclude(state__group__in=status_sets.FINISHED)
    return with_date(rows, author_id, place, params["key"], day)


def with_date(rows, author_id, place, key, day):
    if key in kinds.DATES:
        return rows.filter(**{key: day})
    if not sees(author_id, place, key):
        return rows.none()
    return rows.filter(Exists(item_values.for_outer(key.removeprefix(kinds.PREFIX)).filter(value_date=day)))


def still_due(ctx, event, find, params):
    """A run that waited may be about a date that somebody has moved since."""
    now = dates.local_now()
    rows = find(ctx.author.id, ctx.place, params, now)
    return event.get("date") == now.date().isoformat() and rows.filter(pk=ctx.run.issue_id).exists()


def _load_date(ctx, event):
    params = steps.params_of(steps.get("task_date"), ctx.node, ctx.place)
    return _task(ctx) if not event or still_due(ctx, event, due_tasks, params) else None


steps.register_trigger(
    "task_date",
    icon="calendar-clock",
    fields=(WHERE, *DATE_FIELDS),
    about="task",
    load=_load_date,
    check=_date_check,
    sample={"task": SAMPLE_TASK},
)


# How to find what is due, for each trigger that waits for a date.
_dates = {"task_date": due_tasks}


def register_dates(kind, find):
    _dates[kind] = find


def wait_for_dates():
    return live(*_dates).filter(author__is_active=True).exists()


def sweep_dates(now):
    """Begin the runs of the dates that are reached, once for each item and day."""
    today = now.date().isoformat()
    for kind, find in _dates.items():
        for rule in live(kind).filter(author__is_active=True):
            for id, params in nodes(rule, kind):
                once = f"date:{id}:{params['key']}:{today}:"
                begun = FlowRun.objects.filter(rule=rule, occasion__startswith=once).values("issue_id")
                rows = find(rule.author_id, rule.place, params, now).exclude(pk__in=begun).order_by("pk")
                for issue_id in rows.values_list("pk", flat=True).iterator(chunk_size=500):
                    about = {"event": {"date": today}, "issue_id": issue_id, "occasion": f"{once}{issue_id}"}
                    run.begin(rule.live, id, source="event", author=rule.author, **about)


# By hand.


def read_inputs(fields, given):
    """What a person filled in, by the list of the trigger. `Invalid` names what is wrong."""
    given, found, wrong = given if isinstance(given, dict) else {}, {}, {}
    for field in fields or []:
        key, type = field["key"], field.get("type", "text")
        value = given.get(key)
        if value in (None, "") or isinstance(value, str) and not value.strip():
            found[key] = False if type == "switch" else None
            if field.get("required"):
                wrong[key] = "required"
            continue
        try:
            match type:
                case "number":
                    found[key] = values.plain(values.number(value))
                    wrong |= {} if found[key] is not None else {key: "not_a_number"}
                case "switch":
                    found[key] = bool(value)
                case "date":
                    found[key] = check.same_day(value) and check.same_day(value).isoformat()
                    wrong |= {} if found[key] else {key: "bad_date"}
                case _:
                    found[key] = values.limited(values.storable(values.as_text(value)))
        except Bad as bad:
            wrong[key] = bad.code
    if wrong:
        raise Invalid("invalid_input", {"fields": wrong}, message_key="flows.invalid_input")
    return found


def _try_out(user, params, given):
    """A test without values takes ordinary ones, so that nobody has to fill in a form to look at a flow."""
    if given is None:
        usual = {"number": 1, "switch": True, "date": zones.today().isoformat()}
        fields = params.get("inputs") or []
        given = {field["key"]: usual.get(field.get("type"), field.get("label") or field["key"]) for field in fields}
    return {"inputs": read_inputs(params.get("inputs"), given), "by": str(user.id)}


def _load_manual(ctx, event):
    by = User.objects.filter(id=event.get("by")).first() or ctx.author
    return {"inputs": event.get("inputs") or {}, "by": data.person(by)}


steps.register_trigger(
    "manual",
    icon="mouse-pointer-click",
    fields=(Field("inputs", "inputs"),),
    about="input",
    load=_load_manual,
    example=_try_out,
    sample={"inputs": {}, "by": SAMPLE_PERSON},
)
