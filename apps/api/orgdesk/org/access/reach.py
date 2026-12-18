# SPDX-License-Identifier: AGPL-3.0-only

"""Nobody gets to more through a change of their own without saying why (FR-04.12).

Reach is everything that brings a person to content: permissions, teams and departments, the people they manage and
the people they stand in for. It is compared at the start and at the end of every change. Without a reason the change
is refused with `details.grows`, one line for each thing the person would gain:

    {"kind": "permissions", "place": {"project": id}, "label": "Website", "permissions": ["project.read"]}
    {"kind": "team" | "department" | "manages", "id": id, "label": "Approvers"}
    {"kind": "resolves" | "views" | "approves", "id": request type, "place": {"department": id}, "label": "IT"}

The label of a place is None when the person may not know its name.
"""

from collections import defaultdict
from typing import NamedTuple
from uuid import UUID

from orgdesk.core import audit, i18n, notify
from orgdesk.core.errors import Invalid
from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    DEPT_MEMBERS_MANAGE,
    FOLDER,
    ORG_DEPARTMENTS_MANAGE,
    ORG_GROUPS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_READ,
    TYPE,
)
from orgdesk.org import changes
from orgdesk.org.access import limits, managers, places, read
from orgdesk.org.models import DepartmentMember, Person, TeamMember
from plane.db.models import User

SELF_GRANTED = "access.self_granted"
audit.register_action(SELF_GRANTED, "person", keys=("grows",), reason_required=True)
notify.register_kind(SELF_GRANTED, about_item=False)

# Kinds whose ID is that of a team, a department or a person.
NAMED = {"team": "team", "department": DEPARTMENT, "manages": "person", "stand_ins": "person"}


class Part(NamedTuple):
    """One thing in a person's reach. The managers of its place are told when somebody gives it to themselves."""

    kind: str
    id: UUID | str
    place: tuple | None = None


def _permissions(user_id):
    return _parts("permissions", read.held(user_id))


def _belongs_to(user_id):
    """A team counts when it confers nothing today, because it may tomorrow. What a grant gives to the person by name
    counts besides the same permission through a team, because it stays when they leave the team."""
    teams = TeamMember.objects.filter(user=user_id).values_list("team_id", flat=True)
    departments = DepartmentMember.objects.filter(user=user_id).values_list("department_id", flat=True)
    by_name = read.by_place(read.live_grants().filter(audience__entries__user=user_id))
    return (
        {Part("team", id) for id in teams}
        | {Part("department", id) for id in departments}
        | _parts("permissions_by_name", by_name)
    )


def _manages(user_id):
    return {Part("manages", id) for id in Person.objects.filter(manager=user_id).values_list("user_id", flat=True)}


def _parts(kind, held):
    return {Part(kind, key, place) for place, there in held.items() for key in there.permissions}


_providers = {"permissions": _permissions, "belongs_to": _belongs_to, "manages": _manages}


def register_provider(name, fn):
    """Add a set to the reach. `fn(user_id)` returns `Part`s.

    Every new use of an audience needs one, such as the resolvers of a request type. Audiences are shared, so an entry
    that names the person may have been there before and shows nothing. Give each part a place, or add its kind to
    `NAMED`.
    """
    if name in _providers:
        raise ValueError(f"The reach already has {name!r}")
    _providers[name] = fn


def reach(user_id):
    """{name of the set: its parts}"""
    return {"stand_ins": set()} | {name: parts_of(user_id) for name, parts_of in _providers.items()}


def known(reached, some_places, locale=None):
    """{(place type, ID): its name} for those places and teams that a person with this reach may know by name.

    Who decides about access to a project is not told which project it is.
    """
    held = {(part.id, part.place) for part in reached["permissions"]}

    def may(place):
        if place[0] == DEPARTMENT:  # as in the list of departments
            return (
                (ORG_DEPARTMENTS_MANAGE, (ORGANIZATION, True)) in held
                or (DEPT_MEMBERS_MANAGE, place) in held
                or Part("department", place[1]) in reached["belongs_to"]
            )
        if place[0] == "team":  # a department manager may read more names in the list of teams
            return (ORG_GROUPS_MANAGE, (ORGANIZATION, True)) in held or Part(*place) in reached["belongs_to"]
        if place[0] in (FOLDER, TYPE):  # who holds anything there
            return any(spot == place for _, spot in held)
        return place[0] == ORGANIZATION or (PROJECT_READ, place) in held

    return places.names([place for place in some_places if may(place)], locale or i18n.current_locale())


@changes.at_start
def _remember(ch):
    ch.before["reach"] = reach(ch.actor.id) if ch.actor else {}
    ch.before["places"] = set(places.tree().parent) if ch.actor else set()


@changes.before_commit
def _compare(ch):
    grown = _grown(ch)
    if not grown:
        return
    lines = _lines(grown)
    if not ch.reason:
        raise Invalid("reason_required", {"grows": list(_labelled(ch, lines))}, message_key="access.reason_required")
    ch.audit(SELF_GRANTED, target_id=ch.actor.id, after={"grows": lines})
    _tell(ch, grown)


def _grown(ch):
    if not ch.actor:
        return set()
    before = ch.before["reach"]
    grown = set().union(*(parts - before[name] for name, parts in reach(ch.actor.id).items()))
    if grown:
        # Whoever creates a place has what reaches it, and nothing in it was closed to them.
        new = set(places.tree().parent) - ch.before["places"]
        grown = {part for part in grown if part.place not in new}
    return grown


def _lines(grown):
    """One for the permissions in each place, and one for everything else. IDs and keys only, as the log wants them."""
    permissions, others = defaultdict(set), []
    for kind, id, place in grown:
        if kind in ("permissions", "permissions_by_name"):
            permissions[place].add(id)
        else:
            others.append({"kind": kind, "id": id} | ({"place": dict([place])} if place else {}))
    there = [
        {"kind": "permissions", "place": dict([place]), "permissions": sorted(keys)}
        for place, keys in permissions.items()
    ]
    return sorted(there + others, key=str)


def _labelled(ch, lines):
    """What the person may know by name is asked of their reach before the change, not of the one it would give."""
    in_places = known(ch.before["reach"], [places.key(line["place"]) for line in lines if "place" in line])
    for line in lines:
        if "place" in line:
            yield line | {"label": in_places.get(places.key(line["place"]))}
        else:
            thing = (NAMED[line["kind"]], line["id"])
            yield line | {"label": places.names([thing], i18n.current_locale())[thing]}


def _tell(ch, grown):
    touched = {part.place for part in grown if part.place}
    for part in grown:
        if part.kind in ("team", DEPARTMENT):
            touched |= limits.conferred_by(part.kind, part.id).keys()
        if part.kind == DEPARTMENT:
            touched.add((DEPARTMENT, part.id))
        if NAMED.get(part.kind) == "person":
            _notify(ch, {part.id}, f"access.self_granted_{part.kind}_title")
    for place in touched:
        if place[0] != ORGANIZATION:
            _notify(ch, _managers_of(place), "access.self_granted_title", place)


def _managers_of(place):
    kind, id = place
    if kind == DEPARTMENT:
        return managers.department_managers(id)
    if kind == PROJECT:
        return managers.project_managers(id)
    return read.holders(DEPT_ACCESS_GRANT, {kind: id})


def _notify(ch, people, title_key, place=None):
    for person in User.objects.filter(id__in=people - {ch.actor.id}).select_related("profile"):
        params = {"name": ch.actor.display_name, "reason": ch.reason}
        if place:
            params["place"] = places.names([place], i18n.locale_of(person))[place]
        notify.send(
            SELF_GRANTED,
            [person.id],
            place=dict([place]) if place else None,
            title_key=title_key,
            text_key="access.self_granted_text",
            params=params,
        )
