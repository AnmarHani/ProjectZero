# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Steps on tasks. The actions of a classic rule do the work, so both follow the same rules."""

from types import SimpleNamespace
from uuid import UUID

from projectzero.auto import actions, kinds, registry
from projectzero.auto.events import project_items
from projectzero.auto.flow import check, data, scope, steps, values
from projectzero.auto.flow.people import ids_of
from projectzero.auto.flow.steps import INSIDE, SHOWN_AS, Done, Field
from projectzero.auto.registry import Bad
from projectzero.core.permissions import PROJECT
from projectzero.items import field_access, item_values, query, second_names, status_sets
from plane.db.models import Issue, Label

PRIORITIES = tuple(key for key, _ in Issue.PRIORITY_CHOICES)
SAMPLE_TASK = {
    "id": "00000000-0000-4000-8000-000000000001",
    "code": "WEB-12",
    "title": "Check the contract",
    "text": "The customer sent a new version.",
    "url": "",
    "project": {"id": "00000000-0000-4000-8000-000000000002", "name": "Website"},
    "status": {"id": "00000000-0000-4000-8000-000000000003", "name": "In progress", "group": "started"},
    "priority": "high",
    "start_date": "2030-01-06",
    "due_date": "2030-01-10",
    "assignees": [{"id": "00000000-0000-4000-8000-000000000004", "name": "Sara", "email": "sara@example.com"}],
    "creator": {"id": "00000000-0000-4000-8000-000000000005", "name": "Omar", "email": "omar@example.com"},
    "labels": ["Contract"],
    "parent": None,
    "fields": {},
}
ITEM = Field("item", "item", required=True, templated=True, default="{{ trigger.task.id }}")
ORDERS = {
    "newest": ("-created_at", "-id"),
    "oldest": ("created_at", "id"),
    "updated": ("-updated_at", "-id"),
    "due_date": ("target_date", "created_at", "id"),
}


def _as_rule(ctx, project_id):
    """What the actions of a classic rule ask of theirs."""
    author = ctx.author
    return SimpleNamespace(
        id=ctx.rule.id,
        name=ctx.run.version.name,
        author=author,
        author_id=author.id,
        project_id=project_id,
        department_id=None,
        place={PROJECT: project_id},
    )


def _act(ctx, issue, kind, params):
    action, rule = registry.get_action(kind), _as_rule(ctx, issue.project_id)
    # Asked before the action too, which says no more than that something was not allowed.
    action.check(params, rule.place, rule.author_id)
    action.run(rule, issue, params)
    return _answer(ctx, issue.id)


def _answer(ctx, issue_id):
    return {"task": data.task(ctx.author, issue_id)}


def _preview(ctx, params):
    """What would be done, and the task as it is now. A task that an earlier step only pretended to make is missing."""
    output = {"_preview": True, **params}
    if item := params.get("item"):
        try:
            output["task"] = data.task(ctx.author, data.target(ctx, item).id)
        except Bad:
            output["task"] = None
    return output


def step(kind, icon, *fields, preview=_preview):
    return steps.register(
        kind, "tasks", icon=icon, effect=INSIDE, fields=fields, preview=preview, sample={"task": SAMPLE_TASK}
    )


@step(
    "task_assign",
    "user-plus",
    ITEM,
    Field("mode", "choice", required=True, default="add", options=("add", "replace")),
    Field("people", "people", required=True, templated=True, assignable=True),
    SHOWN_AS,
)
def assign(ctx, params):
    issue = data.target(ctx, params["item"])
    return _act(ctx, issue, "assign", {"mode": params["mode"], "user_ids": _some(ctx, params["people"], issue)})


@step("task_followers", "bell-plus", ITEM, Field("people", "people", required=True, templated=True))
def follow(ctx, params):
    issue = data.target(ctx, params["item"])
    return _act(ctx, issue, "follow", {"user_ids": _some(ctx, params["people"], issue)})


@step("task_status", "circle-dot", ITEM, Field("status", "status", required=True, templated=True), SHOWN_AS)
def set_status(ctx, params):
    issue = data.target(ctx, params["item"])
    return _act(ctx, issue, "set_status", {"state_id": state_id(issue.project_id, params["status"])})


@step(
    "task_comment",
    "message-square",
    ITEM,
    Field("text", "long_text", required=True, templated=True, most=2000),
    SHOWN_AS,
)
def comment(ctx, params):
    return _act(ctx, data.target(ctx, params["item"]), "comment", {"text": params["text"]})


@step(
    "task_update",
    "pencil",
    ITEM,
    Field(
        "changes",
        "changes",
        required=True,
        templated=True,
        options=("title", "text", "priority", "start_date", "target_date"),
    ),
    SHOWN_AS,
)
def update(ctx, params):
    author, issue = ctx.author, data.target(ctx, params["item"])
    rule = _as_rule(ctx, issue.project_id)
    issue = actions.locked(author, issue.project_id, issue.id)
    own, custom = {}, {}
    for change in params["changes"]:
        key, value = change["key"], change["value"]
        if key in check.TEXTS:
            own |= {"name": value} if key == "title" else {"description_html": actions._paragraphs(value)}
        elif key.startswith(kinds.PREFIX):
            custom[key.removeprefix(kinds.PREFIX)] = value
        else:
            value = _day(value) if key in kinds.DATES else value or "none"
            kinds.set_field({"key": key, "value": value}, rule.place, author.id)
            own[key] = value
    _write(rule, issue, own)
    _write_fields(ctx, issue, custom)
    actions.recorded(rule, issue, "set_field")
    return _answer(ctx, issue.id)


def _write(rule, issue, new):
    old = {key: getattr(issue, key) for key in new}
    dates = [str(new.get(key, getattr(issue, key)) or "") for key in ("start_date", "target_date")]
    if all(dates) and dates[0] > dates[1]:
        raise Bad("dates_reversed")
    new = {key: value for key, value in new.items() if str(value or "") != str(old[key] or "")}
    if new:
        actions._activity(rule, actions._change(issue, new), actions.update_issue_activity, new, old)


def _write_fields(ctx, issue, custom):
    if not custom:
        return
    visible = field_access.visible_fields(ctx.author.id, {PROJECT: issue.project_id})
    raw = {id: fitting(visible[id], value) if id in visible else value for id, value in custom.items()}
    item_values.write(ctx.author, issue.id, raw)


def _day(value):
    """A date from an earlier step may carry a time. `{"relative": "in:3:d"}` counts from today."""
    if value in (None, ""):
        return None
    value = actions._date(value)
    day = check.same_day(value)
    if day is None:
        raise Bad("bad_date")
    return day.isoformat()


def fitting(field, value):
    """A value of an earlier step in the form that the field takes. Options and people also go by their names."""
    if value in (None, "", []):
        return None
    match field.type:
        case "date":
            return _day(value)
        case "dropdown" | "labels":
            wanted = value if isinstance(value, list) else [value]
            named = {}
            for option in field.options.all():
                if not option.archived:
                    names = (str(option.id), option.name_en, option.name_ar)
                    named |= {name.strip().casefold(): str(option.id) for name in names if name}
            found = [named.get(values.as_text(each).strip().casefold(), each) for each in wanted]
            return found if field.type == "labels" else found[0]
        case "person" | "department" | "relation":
            return str(scope.uuid_of(value) or value)
        case "people":
            return [str(scope.uuid_of(one) or one) for one in (value if isinstance(value, list) else [value])]
        case "checkbox":
            return {"true": True, "false": False}.get(value.strip().lower(), value) if isinstance(value, str) else value
        case "text" | "long_text" | "link" | "email" | "phone":
            return values.as_text(value)
    return value


def state_id(project_id, wanted):
    """One status by its ID, or the first one of a group."""
    if not wanted.startswith(check.GROUP):
        return wanted
    group = wanted.removeprefix(check.GROUP)
    states = kinds.states({PROJECT: project_id}).select_related("pz_status__status").order_by("sequence", "id")
    for state in states:
        if status_sets.group(state) == group:
            return str(state.id)
    raise Bad("no_such_status")


def label_ids(project_id, wanted):
    rows = list(Label.objects.filter(project_id=project_id))
    arabic = second_names.read("label", [row.id for row in rows])
    known = {}
    for row in rows:
        names = (str(row.id), row.name, arabic.get(row.id, ""))
        known |= {name.strip().casefold(): str(row.id) for name in names if name}
    found = [known.get(name.casefold()) for name in wanted]
    if None in found:
        raise Bad("no_such_label")
    return list(dict.fromkeys(found))


def _some(ctx, people, issue):
    found = ids_of(ctx, people, issue)
    if not found:
        raise Bad("nobody")
    return sorted(found)


@step(
    "task_create",
    "square-plus",
    Field("project", "project", required=True, templated=True),
    Field("title", "text", required=True, templated=True),
    Field("text", "long_text", templated=True),
    Field("assignees", "people", templated=True, assignable=True),
    Field("status", "status", templated=True),
    Field("priority", "choice", default="none", options=PRIORITIES),
    Field("start_date", "date", templated=True),
    Field("due_date", "date", templated=True),
    Field("labels", "labels", templated=True),
    Field("parent", "item", templated=True),
    Field("link", "item", templated=True),
    Field("fields", "changes", templated=True),
    SHOWN_AS,
    preview=lambda ctx, params: {"_preview": True, "task": {**SAMPLE_TASK, "title": params["title"], "id": None}},
)
def create(ctx, params):
    project_id = UUID(params["project"])
    rule, place = _as_rule(ctx, project_id), {PROJECT: project_id}
    more = {"priority": params["priority"] or "none"}
    if params["assignees"]:
        about = ctx.run.issue_id and project_items().filter(id=ctx.run.issue_id).first()
        ids = ids_of(ctx, params["assignees"], about)
        kinds._people(place, {UUID(id) for id in ids}, "assignees", assignable=True)
        more["assignee_ids"] = sorted(ids)
    if params["status"]:
        more["state_id"] = state_id(project_id, params["status"])
        kinds._state_ids(place, {kinds._uuid(more["state_id"], "status")}, "status")
    for key, name in {"start_date": "start_date", "due_date": "target_date"}.items():
        if params[key]:
            more[name] = _day(params[key])
    if more.get("start_date", "") > more.get("target_date", "9999"):
        raise Bad("dates_reversed")
    if params["labels"]:
        more["label_ids"] = label_ids(project_id, params["labels"])
    if params["parent"]:
        parent = data.target(ctx, params["parent"])
        if parent.project_id != project_id:
            raise Bad("parent_elsewhere")
        more["parent_id"] = str(parent.id)
    made = actions._new_task(rule, ctx.workspace_id, project_id, params["title"], params["text"], **more)
    _write_fields(ctx, made, {row["key"].removeprefix(kinds.PREFIX): row["value"] for row in params["fields"] or []})
    if params["link"]:
        other = data.target(ctx, params["link"])
        actions.relate(actions.locked(ctx.author, other.project_id, other.id), made)
    actions.recorded(rule, made, "create_task")
    return _answer(ctx, made.id)


@steps.register(
    "task_find",
    "tasks",
    icon="search",
    fields=(
        Field("project", "project", templated=True),
        Field("conditions", "conditions"),
        Field("order", "choice", required=True, default="newest", options=tuple(ORDERS)),
        Field("limit", "number", required=True, default=20, least=1, most=100),
    ),
    sample={"tasks": [SAMPLE_TASK], "count": 1},
)
def find(ctx, params):
    within = scope.projects(ctx.author.id, ctx.place)
    if params["project"]:
        within &= {UUID(params["project"])}
    rows = project_items().filter(project__in=within)
    if params["conditions"]:
        rows, ignored = query.apply(rows, params["conditions"], ctx.author.id, ctx.place.get(PROJECT))
        if ignored:
            raise Bad("condition_unavailable")
    ids = rows.order_by(*ORDERS[params["order"]]).values_list("id", flat=True)[: int(params["limit"])]
    found = data.tasks(ctx.author, list(dict.fromkeys(ids)))
    return Done({"tasks": found, "count": len(found)})
