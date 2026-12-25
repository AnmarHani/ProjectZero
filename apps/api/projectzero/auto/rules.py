# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Saving a rule gives it the caller's identity, including when another manager takes it over."""

import json
import re
from datetime import datetime
from uuid import UUID

from django.db import transaction

from projectzero.auto import kinds, registry
from projectzero.auto.models import Rule
from projectzero.auto.registry import Bad
from projectzero.core import audit
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_SETTINGS_MANAGE,
    ORG_SETTINGS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_AUTOMATION_MANAGE,
    PROJECT_READ,
)
from projectzero.core.place import given
from projectzero.items import field_access, query
from projectzero.items.field_models import Field
from projectzero.items.query import tree
from projectzero.org import access, service_accounts
from projectzero.org import tree as org_tree
from projectzero.org.models import Department
from projectzero.org.tokens.service import register_lasting
from plane.db.models import Project

LIMIT = 50
PERMISSIONS = {
    PROJECT: PROJECT_AUTOMATION_MANAGE,
    DEPARTMENT: DEPT_SETTINGS_MANAGE,
    ORGANIZATION: ORG_SETTINGS_MANAGE,
}
WRITABLE = {"name", "trigger", "conditions", "actions", "state"}
_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
for event in ("created", "changed", "deleted", "state_changed"):
    audit.register_action("rule." + event, "rule", keys=("name", "state"))


def place_of(data):
    try:
        place = given(data)
    except Invalid:
        raise Bad("invalid_place", "place") from None
    if not (PROJECT in place or DEPARTMENT in place):
        raise Bad("invalid_place", "place")
    return place


def departments(user_id):
    """The IDs of those whose automations the person manages."""
    return [spot[DEPARTMENT] for spot in access.places_with(user_id, DEPT_SETTINGS_MANAGE) if DEPARTMENT in spot]


def manages_all(user_id):
    return access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})


def check_seen(given, changed_at, message="flows.changed_meanwhile"):
    """Refuses to replace or use what somebody else changed since the person had it in front of them."""
    try:
        seen = datetime.fromisoformat(given["updated_at"])
    except (KeyError, TypeError, ValueError):
        raise Bad("bad_value", "updated_at") from None
    if seen != changed_at:
        raise Conflict("changed_meanwhile", message_key=message)


def guard(user_id, place, *, lock=False):
    [permission] = (PERMISSIONS[kind] for kind in place)
    if PROJECT in place:
        if not access.can(user_id, PROJECT_READ, place):
            raise NotFound()
        rows = Project.objects.filter(pk=place[PROJECT], archived_at=None)
    elif ORGANIZATION in place:
        rows = OrgSettings.objects.filter(pk=OrgSettings.get().pk)
    else:
        rows = Department.objects.filter(pk=place[DEPARTMENT])
        if not access.can(user_id, permission, place):
            org_tree.find_department(org_tree.of(user_id), place[DEPARTMENT])
            raise Refused()
    if lock:
        rows = rows.select_for_update(no_key=True)
    if not rows.exists():
        raise NotFound()
    if not access.can(user_id, permission, place):
        raise Refused()


def at(place):
    if ORGANIZATION in place:
        return Rule.objects.filter(project=None, department=None)
    key, id = next(iter(place.items()))
    return Rule.objects.filter(**{key + "_id": id})


def for_place(place, trigger_kind):
    return at(place).filter(state="on", trigger__kind=trigger_kind).order_by("created_at", "id")


def _part(part, find, path, place, author_id):
    name = part.get("kind") if isinstance(part, dict) else None
    kind = find(name, place) if isinstance(name, str) else None
    if not kind or next(iter(place)) not in kind.places:
        raise Bad("unsupported_kind", path + ".kind")
    try:
        kind.check(part, place, author_id)
    except Bad as error:
        raise Bad(error.code, tree.dotted(path, error.path) if error.path else path) from None


def check(rule, author_id):
    if isinstance(rule, dict):
        place = place_of(rule.get("place"))
        trigger, conditions, actions = rule.get("trigger"), rule.get("conditions", {}), rule.get("actions")
    else:
        place = rule.place
        trigger, conditions, actions = rule.trigger, rule.conditions, rule.actions
    if not isinstance(actions, list) or not 1 <= len(actions) <= 10:
        raise Bad("action_count", "actions")
    _part(trigger, registry.get_trigger, "trigger", place, author_id)
    for i, action in enumerate(actions):
        _part(action, registry.get_action, f"actions.{i}", place, author_id)
    if not isinstance(conditions, dict):
        raise Bad("bad_condition", "conditions")
    if conditions:
        check_conditions(conditions, place, author_id, about_request=DEPARTMENT in place)


def check_conditions(conditions, place, author_id, *, about_request=False):
    try:
        ignored = query.check(conditions, author_id, place.get(PROJECT))
    except Invalid as error:
        path = error.details.get("path")
        raise Bad(error.details.get("code", "bad_condition"), "conditions." + path if path else "conditions") from None
    except (TypeError, ValueError, OverflowError):
        raise Bad("bad_condition", "conditions") from None
    if ignored:
        raise Bad("condition_unavailable", "conditions")
    if about_request:
        registry.requests.check_conditions(conditions, place, author_id)
    elif PROJECT in place:
        kinds.check_references(conditions, place, author_id)


def shows_nothing_hidden(user_id, graphs, cache):
    """A flow names fields, projects and request types by their IDs. One that the person may not see hides the flow."""
    if "hidden" not in cache:
        seen = set(field_access.visible_everywhere(user_id))
        # A field that was put away takes no flow with it, unless its values were for some people only.
        put_away = field_access.with_details(Field.objects.exclude(hidden_at=None))
        seen |= {str(field.id) for field in put_away if not field_access.limits_seeing(field)}
        cache["hidden"] = {str(id) for id in Field.objects.values_list("id", flat=True)} - seen
        projects = Project.objects.exclude(id__in=access.readable(user_id)[0].values("id"))
        cache["hidden"] |= {str(id) for id in projects.values_list("id", flat=True)}
        cache["hidden"] |= {str(id) for id in registry.requests.hidden_types(user_id)}
    named = cache["hidden"].intersection(_UUID.findall(json.dumps(graphs).lower()))
    if named and "asked" not in cache:
        # Whoever may send a form knows what it asks, although its questions are fields of nobody else.
        cache["asked"] = registry.requests.asked_of(user_id)
    return not named or named <= cache["asked"]


def visible(user_id, rule, cache):
    """The rule itself can contain the values of private fields, including in nested conditions."""
    if rule.graph is not None and not shows_nothing_hidden(user_id, [rule.graph, rule.live and rule.live.graph], cache):
        return False
    return not rule.is_classic or shows_its_parts(user_id, rule, cache)


def shows_its_parts(user_id, rule, cache):
    """The same without the draft of a flow, which is not what runs."""
    if rule.department_id and not registry.requests.visible(rule, user_id):
        return False
    keys = [part.get("key", "") for part in (rule.trigger, *rule.actions)]
    keys.extend(key.split("__", 1)[0] for _, _, key, _ in tree.conditions(rule.conditions))
    custom = {key.removeprefix(kinds.PREFIX) for key in keys if key.startswith(kinds.PREFIX)}
    if custom:
        scope = tuple(rule.place.items())
        if scope not in cache:
            cache[scope] = set(field_access.visible_fields(user_id, rule.place))
        if not custom <= cache[scope]:
            return False
    for action in rule.actions:
        if action["kind"] == "create_task":
            if "readable" not in cache:
                cache["readable"] = set(access.readable(user_id)[0].values_list("id", flat=True))
            if UUID(str(action["project_id"])) not in cache["readable"]:
                return False
    return True


def one(user_id, rule_id, *, lock=False):
    rows = Rule.objects.select_for_update(of=("self",)) if lock else Rule.objects
    rule = rows.select_related("live").filter(pk=rule_id).first()
    if not rule:
        raise NotFound()
    try:
        guard(user_id, rule.place)
    except Refused:
        # Whoever may not manage it learns nothing, not even that it is there.
        raise NotFound() from None
    if not visible(user_id, rule, {}):
        raise NotFound()
    return rule


def _going_on(user_id, entries):
    ids = {entry.target_id for entry in entries}
    return list(Rule.objects.filter(id__in=ids, state="on").values_list("id", "name"))


register_lasting("rule", _going_on)


def _log(rule, user, event, before=None):
    audit.record(
        "rule." + event,
        actor=user,
        target_id=rule.id,
        project_id=rule.project_id,
        department_id=rule.department_id,
        private=True,
        before=before,
        after={"name": rule.name, "state": rule.state} if event != "deleted" else None,
    )


@transaction.atomic
def save(user, data, rule_id=None):
    if not isinstance(data, dict):
        raise Bad("bad_value")
    before = None
    if rule_id:
        rule = one(user.id, rule_id, lock=True)
        if not rule.is_classic:
            raise Conflict("is_flow", message_key="flows.is_flow")
        # Who saves a rule lends it their rights, so it must be the rule that they saw.
        if "updated_at" in data:
            check_seen(data, rule.updated_at)
        if "place" in data and place_of(data["place"]) != rule.place:
            raise Bad("invalid_place", "place")
        before = {"name": rule.name, "state": rule.state}
    else:
        place = place_of(data.get("place"))
        guard(user.id, place, lock=True)
        if at(place).count() >= LIMIT:
            raise Conflict("too_many_rules", message_key="automation.too_many_rules")
        rule = Rule(project_id=place.get(PROJECT), department_id=place.get(DEPARTMENT))
    if data.keys() - WRITABLE - {"place", "updated_at"}:
        raise Bad("unexpected_parameter")
    for key in WRITABLE & data.keys():
        setattr(rule, key, data[key])
    if not isinstance(rule.name, str) or not 1 <= len(rule.name.strip()) <= 255 or "\0" in rule.name:
        raise Bad("bad_text", "name")
    rule.name = rule.name.strip()
    if rule.state not in ("on", "paused", "off"):
        raise Bad("bad_value", "state")
    if rule_id and "state" not in data and rule.stopped_because in ("failures", "author_gone", service_accounts.PAUSED):
        rule.state = "on"
    rule.stopped_because = None if rule.state == "on" else "by_hand"
    rule.consecutive_failures = 0
    rule.author = user
    check(rule, user.id)
    rule.save()
    _log(rule, user, "changed" if rule_id else "created", before)
    if before and before["state"] != rule.state:
        _log(rule, user, "state_changed", before)
    return rule


@transaction.atomic
def delete(user, rule_id):
    rule = one(user.id, rule_id, lock=True)
    _log(rule, user, "deleted", {"name": rule.name, "state": rule.state})
    rule.delete()
