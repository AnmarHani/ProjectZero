# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The project rule vocabulary. The worker repeats these checks as the current owner."""

import re
from uuid import UUID

from projectzero.auto.registry import Bad, register_action, register_trigger
from projectzero.core import i18n
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_READ
from projectzero.items import field_access, fields, second_names
from projectzero.items.query import conditions, dynamic, tree
from projectzero.org import access
from projectzero.org.gate.project import WRITE_LEVEL
from plane.db.models import Cycle, Issue, Label, Module, ProjectMember, State

DATES = {"start_date", "target_date"}
BUILTIN = DATES | {"priority"}
PREFIX = "customproperty_"


def _keys(params, *names):
    if set(params).difference(names, {"kind"}):
        raise Bad("unexpected_parameter")


def _text(params, key, limit, *, optional=False):
    value = params.get(key, "")
    if not isinstance(value, str) or (not optional and not value.strip()) or len(value) > limit or "\0" in value:
        raise Bad("bad_text", key)


def _uuid(value, path):
    try:
        return UUID(str(value))
    except ValueError:
        raise Bad("unavailable", path) from None


def _ids(params, key):
    value = params.get(key)
    if not isinstance(value, list) or not 1 <= len(value) <= 100:
        raise Bad("unavailable", key)
    ids = {_uuid(v, key) for v in value}
    if len(ids) != len(value):
        raise Bad("unavailable", key)
    return ids


def members(place, *, assignable=False):
    rows = ProjectMember.objects.filter(
        project_id=place[PROJECT],
        is_active=True,
        member__is_active=True,
        member_id__in=access.holders(PROJECT_READ, place),
    )
    if assignable:
        rows = rows.filter(role__gte=WRITE_LEVEL)
    return rows


def _people(place, ids, key, *, assignable=False):
    if not ids <= set(
        members(place, assignable=assignable).filter(member_id__in=ids).values_list("member_id", flat=True)
    ):
        raise Bad("unavailable", key)


def states(place):
    return State.objects.filter(project_id=place[PROJECT], is_triage=False)


def projects(user_id, permission):
    ids = [p[PROJECT] for p in access.places_with(user_id, permission)]
    return access.readable(user_id)[0].filter(id__in=ids, archived_at=None).order_by("name", "id")


def _state_ids(place, ids, key):
    if not ids <= set(states(place).filter(id__in=ids).values_list("id", flat=True)):
        raise Bad("unavailable", key)


def _key(params):
    key = params.get("key")
    if not isinstance(key, str):
        raise Bad("unavailable", "key")
    return key


def _custom(key, place, author_id, *, write=False):
    visible = field_access.visible_fields(author_id, place)
    field_id = key.removeprefix(PREFIX)
    field = visible.get(field_id)
    if not key.startswith(PREFIX) or not field:
        raise Bad("unavailable", "key")
    if write and (
        field.type in fields.COMPUTED
        or field.type in ("file", "files")
        or field_id not in field_access.editable_ids(author_id, place, visible=visible)
    ):
        raise Bad("unavailable", "key")
    return field


def check_references(filters, place, author_id):
    """Plane validates the shape and type of each condition. Verify the selected records belong here too."""
    scoped = {"state_id": State, "label_id": Label, "cycle_id": Cycle, "module_id": Module, "relation": Issue}
    people = {"assignee_id", "created_by_id", "mention_id", "subscriber_id", "person"}
    wanted = {}
    visible = None
    for path, _, lookup, value in tree.conditions(filters):
        key, _, op = lookup.partition("__")
        if op not in ("", "exact", "in"):
            continue
        if key.startswith(PREFIX):
            if visible is None:
                visible = field_access.visible_fields(author_id, place)
            field = visible.get(key.removeprefix(PREFIX))
            if not field:
                raise Bad("condition_unavailable", "conditions")
            key = fields.ONE_OF.get(field.type, field.type)
            if key not in ("person", "relation"):
                continue
        values = set(conditions.listed(value))
        if key in people:
            values -= dynamic.TOKENS
            key = "person"
        if key in scoped or key in ("person", "project_id"):
            wanted.setdefault(key, set()).update(_uuid(v, tree.dotted("conditions", *path, lookup)) for v in values)
        if key == "state_group" and not values <= {
            "backlog",
            "unstarted",
            "started",
            "blocked",
            "completed",
            "cancelled",
        }:
            raise Bad("bad_value", tree.dotted("conditions", *path, lookup))
    for key, ids in wanted.items():
        if key == "person":
            _people(place, ids, "conditions")
        elif key == "project_id":
            if ids != {place[PROJECT]}:
                raise Bad("condition_unavailable", "conditions")
        elif scoped[key].objects.filter(pk__in=ids, project_id=place[PROJECT]).count() != len(ids):
            raise Bad("condition_unavailable", "conditions")


def created(params, place, author_id):
    _keys(params)


def status_changed(params, place, author_id):
    _keys(params, "from", "to")
    for key in ("from", "to"):
        if params.get(key) is not None:
            _state_ids(place, _ids(params, key), key)


def field_changed(params, place, author_id):
    _keys(params, "key")
    key = _key(params)
    if key not in BUILTIN | {"assignees", "labels"}:
        _custom(key, place, author_id)


def date_reached(params, place, author_id):
    _keys(params, "key", "hour", "days")
    key = _key(params)
    if key not in DATES and _custom(key, place, author_id).type != "date":
        raise Bad("unavailable", "key")
    for name, low, high in (("days", -30, 30), ("hour", 0, 23)):
        value = params.get(name)
        if type(value) is not int or not low <= value <= high:
            raise Bad("out_of_range", name)


def assign(params, place, author_id):
    _keys(params, "mode", "user_ids")
    if params.get("mode") not in ("replace", "add"):
        raise Bad("bad_value", "mode")
    _people(place, _ids(params, "user_ids"), "user_ids", assignable=True)


def follow(params, place, author_id):
    _keys(params, "user_ids")
    _people(place, _ids(params, "user_ids"), "user_ids")


def set_status(params, place, author_id):
    _keys(params, "state_id")
    _state_ids(place, {_uuid(params.get("state_id"), "state_id")}, "state_id")


def set_field(params, place, author_id, *, custom=_custom, check_people=_people):
    _keys(params, "key", "value")
    key = _key(params)
    value = params.get("value")
    if "value" not in params:
        raise Bad("bad_value", "value")
    if key == "priority":
        if value not in [name for name, _ in Issue.PRIORITY_CHOICES]:
            raise Bad("bad_value", "value")
        return
    field = None if key in DATES else custom(key, place, author_id, write=True)
    kind = field.type if field else "date"
    if kind == "date" and isinstance(value, dict):
        relative = value.get("relative")
        if (
            set(value) != {"relative"}
            or not isinstance(relative, str)
            or not re.fullmatch("today|in:[0-9]{1,4}:d", relative)
        ):
            raise Bad("bad_value", "value")
        return
    options = [o.id for o in field.options.all() if not o.archived] if field else []
    try:
        cleaned = fields.clean(kind, value, option_ids=options, config=field.config if field else None)
    except (fields.Bad, TypeError, ValueError, OverflowError):
        raise Bad("bad_value", "value") from None
    if cleaned is not None and kind in ("person", "people"):
        check_people(place, {*cleaned} if kind == "people" else {cleaned}, "value")
    if (
        cleaned is not None
        and kind == "relation"
        and (PROJECT not in place or not Issue.issue_objects.filter(pk=cleaned, project_id=place[PROJECT]).exists())
    ):
        raise Bad("unavailable", "value")


def comment(params, place, author_id):
    _keys(params, "text")
    _text(params, "text", 2000)


def notify(params, place, author_id, *, check_people=_people):
    _keys(params, "text", "to")
    _text(params, "text", 500)
    recipients = params.get("to")
    if not isinstance(recipients, list) or not 1 <= len(recipients) <= 100:
        raise Bad("bad_value", "to")
    people = set()
    for target in recipients:
        if isinstance(target, dict) and set(target) == {"person"}:
            people.add(_uuid(target["person"], "to"))
        elif target not in ("assignees", "creator"):
            raise Bad("bad_value", "to")
    if people:
        check_people(place, people, "to")


def create_task(params, place, author_id):
    _keys(params, "project_id", "title", "description")
    _text(params, "title", 255)
    _text(params, "description", 10000, optional=True)
    target = _uuid(params.get("project_id"), "project_id")
    if not projects(author_id, PROJECT_ITEMS_WRITE).filter(pk=target).exists():
        raise Bad("not_allowed", "project_id")


def options(place, author_id, locale):
    people = members(place).order_by("member__display_name", "member_id")
    rows = list(states(place).order_by("sequence", "id"))
    arabic = second_names.read("state", [s.id for s in rows])
    visible = field_access.visible_fields(author_id, place)
    editable = field_access.editable_ids(author_id, place, visible=visible)
    return {
        "states": [
            {"id": s.id, "name": i18n.state_name(s.name, arabic.get(s.id), locale), "group": s.group} for s in rows
        ],
        "people": [
            {"id": p, "display_name": name, "assignable": role >= WRITE_LEVEL}
            for p, name, role in people.values_list("member_id", "member__display_name", "role")
        ],
        "projects": list(projects(author_id, PROJECT_ITEMS_WRITE).values("id", "name")),
        "fields": field_options(visible, editable, locale),
    }


def field_options(visible, editable, locale):
    return [
        {
            "id": field.id,
            "key": PREFIX + id,
            "type": field.type,
            "name": i18n.label(field.name_en, field.name_ar, locale),
            "editable": id in editable and field.type not in ("file", "files"),
            "options": [
                {"id": o.id, "name": i18n.label(o.name_en, o.name_ar, locale)}
                for o in field.options.all()
                if not o.archived
            ],
        }
        for id, field in visible.items()
    ]


for check in (created, status_changed, field_changed, date_reached):
    register_trigger(check.__name__, {PROJECT}, check)
for check in (assign, set_field, set_status, comment, notify, follow, create_task):
    register_action(check.__name__, {PROJECT}, check)
