# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""How far a flow reaches: never outside its place, and there only where its author manages automations."""

from uuid import UUID

from projectzero.auto import kinds
from projectzero.auto.registry import Bad
from projectzero.core.permissions import DEPARTMENT, DEPT_SETTINGS_MANAGE, FOLDER, PROJECT, PROJECT_AUTOMATION_MANAGE
from projectzero.items import field_access
from projectzero.org import access
from projectzero.org.access import places

WHERE = {"projects": PROJECT, "folders": FOLDER, "departments": DEPARTMENT}
EVERYWHERE = "everywhere"


def _inside(place):
    return set(places.tree().under(places.key(place)))


def projects(user_id, place):
    """The IDs of the projects whose tasks a flow of this person may read and change."""
    managed = kinds.projects(user_id, PROJECT_AUTOMATION_MANAGE).values_list("id", flat=True)
    if PROJECT in place:
        return {place[PROJECT]} & set(managed)
    inside = _inside(place)
    return {id for id in managed if (PROJECT, id) in inside}


def departments(user_id, place):
    """Those whose requests a flow of this person may follow."""
    inside = _inside(place)
    found = (spot[DEPARTMENT] for spot in access.places_with(user_id, DEPT_SETTINGS_MANAGE) if DEPARTMENT in spot)
    return {id for id in found if (DEPARTMENT, id) in inside}


def covers(where, spot):
    """Whether the setting `where` of a trigger holds for a project or a department, given as `(kind, id)`."""
    if not where or where.get(EVERYWHERE):
        return True
    [(key, ids)] = where.items()
    return any(kind == WHERE[key] and str(id) in ids for kind, id in places.tree().chain(spot))


def check_where(value, place, user_id):
    """`{"projects": [ids]}`, `{"folders": [ids]}`, `{"departments": [ids]}` or `{"everywhere": true}`."""
    if value == {EVERYWHERE: True}:
        return value
    if not isinstance(value, dict) or len(value) != 1 or (key := next(iter(value))) not in WHERE:
        raise Bad("bad_value")
    if not value[key]:
        raise Bad("required")
    tree, inside = places.tree(), _inside(place)
    managed = {(PROJECT, id) for id in projects(user_id, place)} | {
        (DEPARTMENT, id) for id in departments(user_id, place)
    }
    for id in kinds._ids(value, key):
        spot = (WHERE[key], id)
        if spot not in inside or managed.isdisjoint(tree.under(spot)):
            raise Bad("unavailable")
    return value


def fields(user_id, place):
    """The custom fields that the person may name in a flow of this place, by ID."""
    if PROJECT in place:
        return field_access.visible_fields(user_id, place)
    return field_access.visible_everywhere(user_id)


def spots(user_id, place):
    """The choices of `where`: only places that hold something the person manages."""
    tree = places.tree()
    managed = {(PROJECT, id) for id in projects(user_id, place)} | {
        (DEPARTMENT, id) for id in departments(user_id, place)
    }
    above = {spot for each in managed for spot in tree.chain(each)} & _inside(place)
    return {key: {id for kind, id in above if kind == wanted} for key, wanted in WHERE.items()}


def uuid_of(value):
    """The ID in what a person or an earlier step gave: a text, or an object with one. None for anything else."""
    if isinstance(value, dict):
        value = value.get("id", value.get("person"))
    try:
        return UUID(value) if isinstance(value, str) else value if isinstance(value, UUID) else None
    except ValueError:
        return None
