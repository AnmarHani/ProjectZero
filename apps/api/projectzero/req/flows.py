# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Requests in flows: what starts one, and the steps that change a request. The commands of the request service do the
work, and the choices and checks are those of department rules."""

from datetime import date, datetime
from types import SimpleNamespace
from uuid import UUID

from django.db.models import Q

from projectzero.auto import actions, kinds, retention
from projectzero.auto.flow import data, scope, steps, triggers
from projectzero.auto.flow.people import ids_of
from projectzero.auto.flow.steps import ABOVE_PROJECTS, INSIDE, Field
from projectzero.auto.flow.tasks import PRIORITIES, SAMPLE_TASK, fitting
from projectzero.auto.flow.values import number, plain
from projectzero.auto.registry import Bad
from projectzero.core import audit, i18n, jobs
from projectzero.core.permissions import DEPARTMENT
from projectzero.items import field_access, values
from projectzero.org.models import Department
from projectzero.req import answers, automation, events, queues, types
from projectzero.req.content import assignee
from projectzero.req.models import Request, RequestType, Status
from projectzero.req.service import comments, custom_fields, lifecycle
from plane.db.models import User

IN_WORK = tuple(str(each) for each in lifecycle.IN_WORK)
SAMPLE_REQUEST = {
    **{key: SAMPLE_TASK[key] for key in ("id", "url", "priority", "due_date", "assignees", "fields")},
    "code": "IT-42",
    "title": "New laptop",
    "type": {"id": "00000000-0000-4000-8000-000000000006", "name": "Laptop"},
    "department": {"id": "00000000-0000-4000-8000-000000000007", "name": "IT"},
    "requester": SAMPLE_TASK["creator"],
    "state": "open",
    "status": {"id": "00000000-0000-4000-8000-000000000008", "name": "Open"},
    "answers": {},
}


def _open_to(user_id):
    """Requests that were sent and that the person may read by their role. Emergency access does not count."""
    found = Request.objects.visible_to(user_id, include_emergency=False)
    return found.filter(submitted_at__isnull=False, issue__deleted_at=None).exclude(
        status__standard=Status.Standard.DRAFT
    )


def read(user, ids):
    ids = [id for id in ids if id]
    if not ids:
        return []
    rows = _open_to(user.id).filter(pk__in=ids)
    rows = rows.select_related(
        "issue__project", "type__item_type", "type_version", "department", "status", "requester"
    ).in_bulk()
    return [_one(user, rows[id]) for id in map(UUID, map(str, ids)) if id in rows]


def recent(user, place, params):
    """What a test of a trigger could use, the newest first."""
    spots = scope.departments(user.id, place)
    where = [id for id in spots if scope.covers(params.get("where"), (DEPARTMENT, id))]
    rows = _open_to(user.id).filter(department__in=where)
    if params.get("type"):
        rows = rows.filter(type=scope.uuid_of(params["type"]))
    rows = rows.select_related("issue__project").order_by("-submitted_at", "pk")[:10]
    return [{"id": str(row.pk), "code": queues.number(row.issue), "title": row.issue.name} for row in rows]


def _asker(id):
    return Request.objects.system("whom an automation means by the requester").get(pk=id).asker_id


data.register_requests(read, recent, _asker)


def _one(user, request):
    locale, issue, department = i18n.locale_of(user), request.issue, request.department

    def named(row):
        return i18n.label(row.name_en, row.name_ar, locale)

    visible = field_access.visible_fields(user.id, {DEPARTMENT: department.id})
    own = data.named(values.read([issue.id], visible), visible, locale).get(issue.id, {})
    code = queues.number(issue)
    return {
        "id": str(issue.id),
        "code": code,
        "title": issue.name,
        "url": f"{data.address('browse/')}{code}/",
        "type": {"id": str(request.type_id), "name": named(request.type.item_type)},
        "department": {"id": str(department.id), "name": named(department)},
        "requester": data.person(request.requester),
        "state": request.status.standard,
        "status": {"id": str(request.status_id), "name": named(request.status)},
        "priority": issue.priority,
        "due_date": issue.target_date and issue.target_date.isoformat(),
        "assignees": [data.person(each) for each in assignee.all_of(request)],
        "answers": _answers(request, locale),
        "fields": own,
    }


def _answers(request, locale):
    """What the requester filled in, which everybody who may open the request reads."""
    if not request.type_version:
        return {}
    given, found = values.read([request.pk])[request.pk], {}
    questions = types.questions_of(request.type_version.definition)
    words, files = answers.in_words(questions, given, locale), answers.files(questions, given)
    for question in questions:
        field_id = question["field_id"]
        value = given.get(field_id)
        if value is not None and question["type"] in ("dropdown", "labels", "person", "people", "department"):
            value = words[field_id] or None
        if question["type"] in ("file", "files"):
            value = ", ".join(file["name"] for file in files.get(field_id, ())) or None
        if question["type"] == "number":
            value = plain(number(value))
        found[field_id] = value.isoformat() if isinstance(value, date) else value
    return found


# What starts a flow.

WHERE = Field("where", "where", required=True, default={"everywhere": True}, places=frozenset(("organization",)))
TYPE = Field("type", "choice", source="types")


def _check_type(place, user_id, params):
    """The type is one that the person knows, in a department of this flow."""
    if not params.get("type"):
        return
    row = RequestType.objects.filter(pk=scope.uuid_of(params["type"])).first()
    if not row or row.department_id not in scope.departments(user_id, place):
        raise Bad("unavailable", "type")
    if not automation._types({DEPARTMENT: row.department_id}, user_id).filter(pk=row.pk).exists():
        raise Bad("unavailable", "type")


def _load(ctx, event):
    request = next(iter(data.requests(ctx.author, [ctx.run.issue_id])), None)
    if not request or UUID(request["department"]["id"]) not in scope.departments(ctx.author.id, ctx.place):
        return None
    by = event.get("by")
    if not event:  # a test
        by = ctx.author.id
    person = by and User.objects.filter(id=by).first()
    return {"request": request, "by": data.person(person)}


def _load_changed(ctx, event):
    """Answers that were saved as a draft can arrive after the request was sent, and are no change of it."""
    key, row = ctx.node["params"].get("key"), _open_to(ctx.author.id).filter(pk=ctx.run.issue_id).first()
    if not row or not _is_type(ctx.node["params"], {"type": str(row.type_id)}):
        return None
    if key and not triggers.sees(ctx.author.id, ctx.place, key):
        return None
    at = event.get("at") and datetime.fromisoformat(event["at"])
    if event and key.startswith(kinds.PREFIX) and (event.get("created") or at and at < row.submitted_at):
        return None
    found = _load(ctx, event)
    return found and {**found, "key": key}


def _is_type(params, detail):
    return not params.get("type") or params["type"] == detail.get("type")


def _trigger(kind, icon, *fields, matches=None, load=_load, check=_check_type):
    steps.register_trigger(
        kind,
        icon=icon,
        places=ABOVE_PROJECTS,
        fields=(WHERE, TYPE, *fields),
        about="request",
        load=load,
        matches=matches or _is_type,
        sample={"request": SAMPLE_REQUEST, "by": SAMPLE_REQUEST["requester"]},
        check=check,
    )


_trigger("request_submitted", "send")
_trigger("request_approved", "badge-check")
_trigger("request_rejected", "ban")
_trigger(
    "request_status_changed",
    "circle-dot",
    Field("to", "choices", options=IN_WORK),
    matches=lambda params, detail: (
        _is_type(params, detail) and (not params.get("to") or detail["state"] in params["to"])
    ),
)
_trigger("request_resolved", "circle-check")
_trigger("request_reopened", "rotate-ccw")
_trigger(
    "request_field_changed",
    "pencil",
    Field("key", "field", required=True, options=tuple(sorted(automation.CHANGE_KEYS))),
    matches=lambda params, detail: params["key"] in detail["keys"],
    load=_load_changed,
)


def _check_date(place, user_id, params):
    _check_type(place, user_id, params)
    triggers._date_check(place, user_id, params)


def due(author_id, place, params, now):
    """The open requests whose date is reached, among those that the author may read."""
    day, spots = triggers.day_for(params, now), scope.departments(author_id, place)
    where = [id for id in spots if scope.covers(params.get("where"), (DEPARTMENT, id))]
    rows = _open_to(author_id).filter(department__in=where, status__standard__in=lifecycle.IN_WORK)
    if params.get("type"):
        rows = rows.filter(type=params["type"])
    if day is None:
        return rows.none()
    if params["key"] in kinds.DATES:
        return rows.filter(**{f"issue__{params['key']}": day})
    return triggers.with_date(rows, author_id, place, params["key"], day)


def _load_date(ctx, event):
    params = steps.params_of(steps.get("request_date"), ctx.node, ctx.place)
    if event and not triggers.still_due(ctx, event, due, params):
        return None
    found = _load(ctx, event)
    return found and {"request": found["request"]}


_trigger("request_date", "calendar-clock", *triggers.DATE_FIELDS, load=_load_date, check=_check_date)
triggers.register_dates("request_date", due)


def happened(kind, request, actor, **detail):
    spot = (DEPARTMENT, request.department_id)
    by = str(actor.id) if actor else None
    detail = {"type": str(request.type_id), "state": request.status.standard, "by": by, **detail}
    triggers.fire(kind, spot, request.pk, detail, chain=triggers.chain_here())


def field_events(change, keys):
    """`keys` are those of the changed fields that rules know. Whether the author may read the request, and whether it
    is of the right type, is asked when the run begins."""
    rows = Department.objects.filter(queue_project__project_issue=change.issue_id)
    department_id = rows.values_list("id", flat=True).first()
    if not department_id:
        return
    current = jobs.current_job()
    chain = None if change.by_person else (change.chain_id, change.depth + 1)
    once, since = (f"change:{current.id}", current.created_at) if current else (None, None)
    detail = {"keys": sorted(keys), "created": change.created, "at": since and since.isoformat()}
    spot = (DEPARTMENT, department_id)
    triggers.fire("request_field_changed", spot, change.issue_id, detail, chain=chain, occasion=once, since=since)


# Steps.

# The names that the audit log has for them.
AUDITED = {
    "request_assign": "assign",
    "request_status": "set_status",
    "request_field": "set_field",
    "request_note": "comment",
}
ITEM = Field("item", "item", required=True, templated=True, default="{{ trigger.request.id }}")


def _target(ctx, value):
    code, _, number = str(value).rpartition("-")
    named = Q(pk=scope.uuid_of(value))
    if number.isdecimal() and scope.uuid_of(value) is None:
        named = Q(department__code=code.upper(), issue__sequence_id=int(number))
    request = _open_to(ctx.author.id).filter(named).first()
    is_near = request and request.department_id in scope.departments(ctx.author.id, ctx.place)
    if not request or not (is_near or data.made_here(ctx, "request", request.pk)):
        raise Bad("target_gone")
    return request


def _step(kind, icon, *fields):
    """The step changes the request that `item` names and then gives it as it is."""

    def bind(change):
        def run(ctx, params):
            request = _target(ctx, params["item"])
            change(ctx, request, params)
            audit.record(
                "request.automated",
                actor=ctx.author,
                department_id=request.department_id,
                target_id=request.pk,
                rule_id=ctx.rule.id,
                private=True,
                after={"kind": AUDITED[kind]},
            )
            return {"request": next(iter(data.requests(ctx.author, [request.pk])), None)}

        steps.register(
            kind,
            "requests",
            icon=icon,
            effect=INSIDE,
            places=ABOVE_PROJECTS,
            fields=(ITEM, *fields, steps.SHOWN_AS),
            preview=_preview,
            sample={"request": SAMPLE_REQUEST},
        )(run)
        return change

    return bind


def _preview(ctx, params):
    output = {"_preview": True, **params, "request": None}
    try:
        output["request"] = next(iter(data.requests(ctx.author, [_target(ctx, params["item"]).pk])), None)
    except Bad:
        pass
    return output


@_step("request_assign", "user-plus", Field("people", "people", required=True, templated=True))
def _assign(ctx, request, params):
    ids = ids_of(ctx, params["people"], SimpleNamespace(id=request.pk, created_by_id=request.asker_id))
    if len(ids) != 1:
        raise Bad("one_person" if ids else "nobody")
    lifecycle.assign(ctx.author, request.pk, UUID(ids.pop()))


@_step("request_status", "circle-dot", Field("status", "choice", required=True, options=IN_WORK))
def _set_status(ctx, request, params):
    lifecycle.transition(ctx.author, request.pk, params["status"])


@_step(
    "request_field",
    "pencil",
    Field("changes", "changes", required=True, templated=True, options=("priority",)),
)
def _set_field(ctx, request, params):
    place = {DEPARTMENT: request.department_id}
    visible = field_access.visible_fields(ctx.author.id, place)
    for change in params["changes"]:
        key, value = change["key"], change["value"]
        if key == "priority":
            if (value or "none") not in PRIORITIES:
                raise Bad("bad_value", "changes")
            lifecycle.set_priority(ctx.author, request.pk, value or "none")
            continue
        field_id = key.removeprefix(kinds.PREFIX)
        if field_id not in visible:
            raise Bad("unavailable", "changes")
        custom_fields.write(ctx.author, request.pk, field_id, fitting(visible[field_id], actions._date(value)))


@_step("request_note", "sticky-note", Field("text", "long_text", required=True, templated=True, most=2000))
def _note(ctx, request, params):
    comments.add(ctx.author, request.pk, actions.written(ctx.rule, params["text"]), private=True)


@events.on("deleted")
def _forget_runs(request, actor, **data):
    retention.forget(request.pk)
