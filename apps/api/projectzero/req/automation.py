# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Department rules. Only the request service can change a request or advance its lifecycle."""

import sys
from uuid import UUID

from projectzero.auto import actions, kinds, registry
from projectzero.auto import events as automation
from projectzero.auto.models import Rule
from projectzero.auto.registry import Bad
from projectzero.core import i18n, jobs, notify
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_REQUESTS_ASSIGN,
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    DEPT_REQUESTS_SUBMIT_FOR,
    DEPT_TYPES_MANAGE,
    PROJECT_ITEMS_WRITE,
    TYPE_REQUEST,
    TYPE_REQUESTS_READ,
)
from projectzero.items import field_access
from projectzero.items.query import conditions, dynamic, tree
from projectzero.org import access, people
from projectzero.req import events, queues, types
from projectzero.req.content import assignee
from projectzero.req.models import Request, RequestType, Status, Step, TypeVersion
from projectzero.req.service import comments, custom_fields, lifecycle

PLACE = {DEPARTMENT}
CHANGE_KEYS = kinds.BUILTIN | {"assignees"}
MAY_SEND = (TYPE_REQUEST, DEPT_REQUESTS_SUBMIT_FOR)
TYPE_ACCESS = (DEPT_REQUESTS_READ_ALL, DEPT_REQUESTS_RESOLVE, TYPE_REQUESTS_READ, DEPT_TYPES_MANAGE, *MAY_SEND)


def _types(place, user_id):
    allowed = _types_with(user_id, TYPE_ACCESS)
    return RequestType.objects.filter(
        department_id=place[DEPARTMENT], id__in=allowed, state=RequestType.State.PUBLISHED
    )


def _types_with(user_id, permissions):
    return set().union(*(access.types_with(user_id, key) for key in permissions))


def hidden_types(user_id):
    """The IDs of the request types that the person does not know of."""
    return RequestType.objects.exclude(id__in=_types_with(user_id, TYPE_ACCESS)).values_list("id", flat=True)


def asked_of(user_id):
    """The IDs of every question that a form had whenever it was published, of the forms that the person may send."""
    versions = TypeVersion.objects.filter(type__in=_types_with(user_id, MAY_SEND)).values_list("definition", flat=True)
    return {question["field_id"] for definition in versions for question in types.questions_of(definition)}


def _states(place):
    return Status.objects.filter(department_id=place[DEPARTMENT], standard__in=lifecycle.IN_WORK, is_system=True)


def standards(ids):
    """The keys of the statuses with these IDs, such as "in_progress"."""
    return sorted(Status.objects.filter(id__in=ids).values_list("standard", flat=True))


def _fields(place, user_id):
    if not field_access.may_list(user_id, place):
        return {}
    return field_access.visible_fields(user_id, place)


def options(place, author_id, locale):
    available = _types(place, author_id).select_related("item_type").defer("draft").order_by("sort_order", "id")
    resolvers = set()
    for request_type in available:
        resolvers.update(types.resolvers(request_type))
    visible = _fields(place, author_id)
    editable = set()
    if access.anywhere_in(author_id, {DEPT_REQUESTS_ASSIGN, DEPT_REQUESTS_RESOLVE}, place):
        editable = {key for key, field in visible.items() if custom_fields.editable(author_id, field)}

    def label(row):
        return i18n.label(row.name_en, row.name_ar, locale)

    return {
        "types": [{"id": t.id, "name": label(t.item_type)} for t in available],
        "states": [{"id": s.id, "name": label(s), "group": s.standard} for s in _states(place).order_by("position")],
        "people": [
            {"id": id, "display_name": name, "assignable": id in resolvers}
            for id, name in people.active().order_by("display_name", "id").values_list("id", "display_name")
        ],
        "projects": list(kinds.projects(author_id, PROJECT_ITEMS_WRITE).values("id", "name")),
        "fields": kinds.field_options(visible, editable, locale),
    }


def visible(rule, user_id):
    """The generic rule reader checks individual field and project references."""
    if rule.trigger.get("type") and not _types(rule.place, user_id).filter(pk=rule.trigger["type"]).exists():
        return False
    keys = [part.get("key", "") for part in (rule.trigger, *rule.actions)]
    keys.extend(key for _, _, key, _ in tree.conditions(rule.conditions))
    return not any(key.startswith(kinds.PREFIX) for key in keys) or field_access.may_list(user_id, rule.place)


def rows(rule, user_id):
    found = (
        Request.objects.visible_to(user_id, include_emergency=False)
        .filter(department_id=rule.department_id, submitted_at__isnull=False, issue__deleted_at=None)
        .exclude(status__standard=Status.Standard.DRAFT)
        .select_related("issue__project")
    )
    if rule.trigger.get("type"):
        found = found.filter(type_id=rule.trigger["type"])
    return found


def open_rows(rule, user_id):
    return rows(rule, user_id).filter(status__standard__in=lifecycle.IN_WORK)


def links(rule, user_id, ids):
    found = rows(rule, user_id).filter(pk__in=ids).only("issue__sequence_id", "issue__project__identifier")
    return {r.pk: {"id": r.pk, "ref": queues.number(r.issue)} for r in found}


def _people(place, ids, key):
    if people.active().filter(pk__in=ids).count() != len(ids):
        raise Bad("unavailable", key)


def check_conditions(filters, place, author_id):
    """query.check validates the tree globally. Only allow fields of this department and ordinary request dates."""
    visible = None
    for path, _, lookup, raw in tree.conditions(filters):
        key, _, operator = lookup.partition("__")
        if key in kinds.BUILTIN | {"created_at", "updated_at"}:
            continue
        if visible is None:
            visible = _fields(place, author_id)
        field = visible.get(key.removeprefix(kinds.PREFIX))
        if not key.startswith(kinds.PREFIX) or not field or field.type == "relation":
            raise Bad("condition_unavailable", tree.dotted("conditions", *path, lookup))
        if field.type == "person" and operator == "in":
            ids = set(conditions.listed(raw)) - dynamic.TOKENS
            _people(place, {kinds._uuid(id, "conditions") for id in ids}, "conditions")


def _trigger(params, place, author_id):
    params = params.copy()
    type_id = params.pop("type", None)
    if type_id is not None and not _types(place, author_id).filter(pk=kinds._uuid(type_id, "type")).exists():
        raise Bad("unavailable", "type")
    match params["kind"]:
        case "request_status_changed":
            kinds._keys(params, "to")
            if params.get("to") is not None:
                ids = kinds._ids(params, "to")
                if _states(place).filter(id__in=ids).count() != len(ids):
                    raise Bad("unavailable", "to")
        case "field_changed" | "date_reached":
            key = kinds._key(params)
            if key not in CHANGE_KEYS and not field_access.may_list(author_id, place):
                raise Bad("unavailable", "key")
            if params["kind"] == "date_reached":
                kinds.date_reached(params, place, author_id)
            elif key == "labels":
                raise Bad("unavailable", "key")
            else:
                kinds.field_changed(params, place, author_id)
        case _:
            kinds._keys(params)


def _check_assign(params, place, author_id):
    kinds._keys(params, "mode", "user_ids")
    if params.get("mode") not in ("replace", "add"):
        raise Bad("bad_value", "mode")
    ids = kinds._ids(params, "user_ids")
    if len(ids) != 1:
        raise Bad("unavailable", "user_ids")
    _people(place, ids, "user_ids")


def _assign(rule, request, params):
    return lifecycle.assign(rule.author, request.pk, UUID(params["user_ids"][0]))


def _state(params, place, author_id):
    kinds._keys(params, "state_id")
    status = _states(place).filter(pk=kinds._uuid(params.get("state_id"), "state_id")).first()
    if not status:
        raise Bad("unavailable", "state_id")
    return status.standard


def _set_status(rule, request, params):
    return lifecycle.transition(rule.author, request.pk, _state(params, rule.place, rule.author_id))


def _editable(key, place, author_id, *, write):
    field = _fields(place, author_id).get(key.removeprefix(kinds.PREFIX))
    if not key.startswith(kinds.PREFIX) or not field or not custom_fields.editable(author_id, field):
        raise Bad("unavailable", "key")
    return field


def _check_field(params, place, author_id):
    if kinds._key(params) in kinds.DATES:
        raise Bad("unavailable", "key")
    kinds.set_field(params, place, author_id, custom=_editable, check_people=_people)


def _set_field(rule, request, params):
    key = params["key"]
    if key == "priority":
        return lifecycle.set_priority(rule.author, request.pk, params["value"])
    return custom_fields.write(rule.author, request.pk, key.removeprefix(kinds.PREFIX), actions._date(params["value"]))


def _comment(rule, request, params):
    comments.add(rule.author, request.pk, actions.written(rule, params["text"]), private=True)
    return request


def _check_notify(params, place, author_id):
    kinds.notify(params, place, author_id, check_people=_people)


def _notify(rule, request, params):
    recipients = set()
    for target in params["to"]:
        if target == "creator":
            recipients.add(request.asker_id)
        elif target == "assignees":
            recipients.update(holder.id for holder in assignee.all_of(request))
        else:
            recipients.add(UUID(target["person"]))
    readers = {
        id
        for id in recipients
        if id and Request.objects.visible_to(id, include_emergency=False).filter(pk=request.pk).exists()
    }
    if readers:
        notify.send(
            actions.NOTICE,
            readers,
            item_id=request.pk,
            title_key="notices.auto_rule_title",
            text_key="notices.auto_rule_text",
            params={"text": params["text"]},
            open={"type": "request", "id": str(request.pk), "number": queues.number(request.issue)},
        )
    return request


def _create_task(rule, request, params):
    return actions.create_from_request(rule, request.issue, params, queues.number(request.issue))


def _emit(request, actor, kind, **detail):
    if request.submitted_at:
        automation.emit({DEPARTMENT: request.department_id}, kind, request.pk, {"type": str(request.type_id), **detail})
        from projectzero.req import flows  # It builds on this module.

        flows.happened(kind, request, actor)


@events.on("submitted")
def _submitted(request, actor, **data):
    _emit(request, actor, "request_submitted")


@events.on("opened")
def _approved(request, actor, **data):
    # Without steps, or when its answers skip them all, it opens and nobody has approved it.
    if Step.objects.approved(request).exists():
        _emit(request, actor, "request_approved")


@events.on("rejected")
def _rejected(request, actor, **data):
    _emit(request, actor, "request_rejected")


@events.on("resolved")
def _resolved(request, actor, **data):
    _emit(request, actor, "request_resolved")


@events.on("taken")
@events.on("assignment_status_changed")
@events.on("status_changed")
@events.on("reopened")
def _transitioned(request, actor, before=None, **data):
    if before == Status.Standard.RESOLVED:
        _emit(request, actor, "request_reopened")
    # A rule names the standard ones, whatever the department's own is called.
    status = queues.status(request.department_id, request.status.standard)
    _emit(request, actor, "request_status_changed", to=str(status.id))


def field_events(change):
    """Use the same coalesced change feed as projects. A queue has no members, so look through a rule author's eyes."""
    keys = (change.columns & CHANGE_KEYS) | {kinds.PREFIX + str(id) for id in change.fields}
    if not keys:
        return
    from projectzero.req import flows

    flows.field_events(change, keys)
    candidates = Rule.objects.filter(
        department__queue_project__project_issue__id=change.issue_id,
        state="on",
        trigger__kind="field_changed",
        trigger__key__in=sorted(keys),
    ).only("department_id", "project_id", "author_id", "trigger")
    for rule in candidates:
        found = rows(rule, rule.author_id).filter(pk=change.issue_id).values_list("type_id", "submitted_at").first()
        if not found:
            continue
        type_id, submitted_at = found
        chain = None if change.by_person else (change.chain_id, change.depth + 1)
        current = jobs.current_job()
        for key in sorted(keys):
            # Answers saved as a draft can be delivered after submission, coalesced with the state change.
            if key.startswith(kinds.PREFIX) and (change.created or current and current.created_at < submitted_at):
                continue
            detail = {"key": key, "type": str(type_id)}
            automation.emit(rule.place, "field_changed", change.issue_id, detail, chain=chain)
        break


for kind in (
    "request_submitted",
    "request_approved",
    "request_rejected",
    "request_status_changed",
    "request_resolved",
    "request_reopened",
    "field_changed",
    "date_reached",
):
    registry.register_trigger(kind, PLACE, _trigger)
registry.register_action("assign", PLACE, _check_assign, _assign)
registry.register_action("set_status", PLACE, _state, _set_status)
registry.register_action("set_field", PLACE, _check_field, _set_field)
registry.register_action("comment", PLACE, kinds.comment, _comment)
registry.register_action("notify", PLACE, _check_notify, _notify)
registry.register_action("create_task", PLACE, kinds.create_task, _create_task)
registry.register_requests(sys.modules[__name__])
