# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict
from functools import reduce
from operator import or_
from typing import NamedTuple

from django.db.models import Q
from django.utils import timezone

from projectzero.core import by_token
from projectzero.core.errors import Invalid
from projectzero.core.permissions import (
    CATALOGUE,
    KINDS,
    ORG_EMERGENCY_USE,
    ORGANIZATION,
    PROJECT,
    PROJECT_READ,
    TYPE,
    tier_of,
)
from projectzero.org import audience, changes, people
from projectzero.org.access import places
from projectzero.org.models import Grant, ItemAccess
from plane.db.models import Issue


class Held(NamedTuple):
    """What reaches a person in one place, from grants on it and on every place above it."""

    # The keys that act here.
    permissions: frozenset = frozenset()
    # The highest level in Plane among the roles that reach a project.
    tier: int = 0
    # The IDs of the roles that reach the place.
    roles: frozenset = frozenset()
    # Every key of those roles, whether or not it acts here. A direct key only from a grant on the very place.
    flowing: frozenset = frozenset()
    # (role ID, the place of the grant it comes from as `places.key` gives it), for each grant that reaches it.
    sources: frozenset = frozenset()


@changes.once_per_request
def whole(user_id):
    """{(place type, ID): Held} for every place that one of the person's roles reaches. The organization has the ID
    True. The same few queries for any number of places."""
    return by_place(live_grants().filter(audience__in=audience.audiences_of(user_id)))


def held(user_id):
    """The same, or what is left of it for an access token that is limited to some places, while its call is answered.

    A change that a call makes still works with everything the person has. Otherwise it would take away what lies
    outside those places.
    """
    if by_token.places_of(user_id) is None or changes.is_open():
        return whole(user_id)
    return _limited(user_id)


@changes.once_per_request
def _limited(user_id):
    tree = places.tree()
    inside = {spot for place in by_token.places_of(user_id) for spot in tree.under(places.key(places.given(place)))}
    return {place: there for place, there in whole(user_id).items() if place in inside}


def live_grants():
    """Those that count. A grant in a deleted project or in the queue of a department gives nothing."""
    return Grant.objects.filter(Q(project=None) | Q(project__in=places.projects()), revoked_at=None)


def by_place(grants):
    """What these grants give together, in the form of `held`. A role given on a place holds in every place under it,
    also in those that are added later, because nothing is copied."""
    return from_grants(grants.select_related("role"), places.tree())


def from_grants(grants, tree):
    """Evaluate already loaded grants against this tree, including a proposed move."""
    found = defaultdict(lambda: (set(), [0], set(), set(), set()))
    for grant in grants:
        start = places.key(grant.place)
        keys = {key for key in grant.role.permissions if key in CATALOGUE}
        flows = {key for key in keys if not CATALOGUE[key].direct}
        for place in tree.under(start):
            here = keys if place == start else flows
            acting = {key for key in here if place[0] in CATALOGUE[key].acts_on}
            permissions, tier, roles, flowing, sources = found[place]
            permissions |= acting
            tier[0] = max(tier[0], tier_of(acting) or 0)
            roles.add(grant.role_id)
            flowing |= here
            sources.add((grant.role_id, start))
    return {
        place: Held(frozenset(permissions), tier, frozenset(roles), frozenset(flowing), frozenset(sources))
        for place, (permissions, [tier], roles, flowing, sources) in found.items()
    }


def conferred(role, kind):
    """What a role does in a kind of place, whatever else it holds."""
    return {key for key in role.permissions if key in CATALOGUE and kind in CATALOGUE[key].acts_on}


def _at(user_id, place):
    try:
        there = places.key(places.given(place))
    except Invalid:
        return Held()
    return held(user_id).get(there, Held())


def permissions(user_id, place):
    """The union over the person's grants on the place and above it. No grant takes anything away."""
    return _at(user_id, place).permissions


def can(user_id, permission, place):
    return permission in permissions(user_id, place)


def tier(user_id, project_id):
    """The person's level in Plane for this project: 20, 15, 5, or 0 without a role that reaches it."""
    return _at(user_id, {PROJECT: project_id}).tier


def roles_at(user_id, place):
    """The IDs of the roles that reach the person in this place."""
    return set(_at(user_id, place).roles)


def roles_within(user_id, place, kinds=()):
    """The IDs of the roles that reach the person in the place, or in a place of these kinds under it."""
    there, tree = places.key(places.given(place)), places.tree()
    found = set()
    for spot, reached in held(user_id).items():
        if spot == there or spot[0] in kinds and there in tree.chain(spot):
            found |= reached.roles
    return found


def places_with(user_id, permission):
    """Every place where the person holds the permission."""
    return [{place_type: id} for (place_type, id), there in held(user_id).items() if permission in there.permissions]


def types_with(user_id, permission):
    """The IDs of the request and issue types where the person holds the permission, for `type__in`."""
    return {id for (kind, id), there in held(user_id).items() if kind == TYPE and permission in there.permissions}


def anywhere_in(user_id, wanted, place):
    """Whether the person holds one of the permissions `wanted` in the place or in any place under it."""
    there, tree = places.key(place), places.tree()
    return any(there in tree.chain(spot) for spot, found in held(user_id).items() if found.permissions & set(wanted))


def holders(permission, place):
    """The IDs of everyone who holds the permission in the place, through a grant on it or above it."""
    there = places.key(places.given(place))
    meaning = CATALOGUE.get(permission)
    chain = places.tree().chain(there)
    if not meaning or not chain or there[0] not in meaning.acts_on:
        return set()
    on = reduce(or_, (Q(**Grant.columns(dict([spot]))) for spot in (chain[:1] if meaning.direct else chain)))
    grants = live_grants().filter(on, role__permissions__contains=[permission])
    return audience.members(*grants.values_list("audience_id", flat=True))


def reached_by(place):
    """The IDs of everyone, also service accounts, whom a grant on the place or above it reaches there."""
    chain = places.tree().chain(places.key(places.given(place)))
    if not chain:
        return set()
    on = reduce(or_, (Q(**Grant.columns(dict([spot]))) for spot in chain))
    return audience.reached(*live_grants().filter(on).values_list("audience_id", flat=True))


def everything(user_id):
    """The person's permissions by place, with what flows down counted, only where they hold something."""
    found = {ORGANIZATION: set(), **{f"{kind}s": {} for kind in KINDS if kind != ORGANIZATION}}
    for (place_type, id), there in held(user_id).items():
        if place_type == ORGANIZATION:
            found[ORGANIZATION] = set(there.permissions)
        elif there.permissions:
            found[f"{place_type}s"][id] = set(there.permissions)
    return found


def can_open(user_id, issue_id):
    return bool(visible_issue_ids(user_id, [issue_id]))


def readable(user_id):
    """The projects that the person may read through a role, and the IDs of single items through emergency access."""
    held = [place[PROJECT] for place in places_with(user_id, PROJECT_READ)]
    return places.projects().filter(id__in=held), emergency_access(user_id).values_list("issue", flat=True)


def visible_issue_ids(user_id, issue_ids):
    """The IDs of those items that the person may read: in a project through a role there or through emergency access,
    in the queue of a department as `register_queue_rule` says."""
    projects, lent = readable(user_id)
    rows = Issue.objects.filter(
        Q(project__in=projects) | Q(id__in=lent), id__in=issue_ids, project__in=places.projects()
    )
    found = set(rows.values_list("id", flat=True))
    if len(found) == len(issue_ids) or not _reads_requests(user_id):
        return found
    return found | _queue_rule(user_id, issue_ids)


def _reads_requests(user_id):
    """An access token may be without them. One for some places is too, because whoever sent a request, decides about
    it or stands in reads it without any role, so no place says whether it lies outside."""
    return not by_token.is_of(user_id) or by_token.allows("requests") and by_token.places_of(user_id) is None


def _queue_rule(user_id, issue_ids):
    return set()


def register_queue_rule(fn):
    """`fn(user_id, issue_ids)` returns the IDs of those requests that the person may read. `projectzero.req` has the
    rule, which this app may not import. Until it is there, nobody reads a request."""
    global _queue_rule
    _queue_rule = fn
    return fn


def emergency_access(user_id):
    """What the person opened with a reason. It ends early when they lose the right to open anything that way. They
    opened it to read it themselves, so no program with a token of theirs does."""
    if by_token.is_of(user_id) or not can(user_id, ORG_EMERGENCY_USE, {ORGANIZATION: True}):
        return ItemAccess.objects.none()
    return ItemAccess.objects.filter(user=user_id, user__in=people.active(), expires_at__gt=timezone.now())


def emergency_readers(issue_id):
    """The access of everybody who can open this item that way now, one for each person."""
    rows = ItemAccess.objects.filter(
        issue=issue_id,
        user__in=people.active().filter(id__in=holders(ORG_EMERGENCY_USE, {ORGANIZATION: True})),
        expires_at__gt=timezone.now(),
    )
    return list(rows.select_related("user").order_by("user_id", "-expires_at").distinct("user_id"))


def given_on(place, permission):
    """The audiences of the live grants on this very place whose role holds the permission, for `audience__in`."""
    on = live_grants().filter(role__permissions__contains=[permission], **Grant.columns(places.given(place)))
    return on.values("audience")


def named_teams(permission, spots, *, child_kind=None):
    """Teams named by a live grant of this permission, never inferred from a member or a department."""
    tree = places.tree()
    sources = defaultdict(set)
    for spot in spots:
        if child_kind and CATALOGUE[permission].direct:
            continue
        if (child_kind or spot[0]) in CATALOGUE[permission].acts_on:
            for parent in tree.chain(spot)[:1] if CATALOGUE[permission].direct else tree.chain(spot):
                sources[parent].add(spot)
    found = defaultdict(set)
    if not sources:
        return found
    grants = live_grants().filter(role__permissions__contains=[permission], audience__entries__team__isnull=False)
    for kind, department, folder, project, type_id, team in grants.values_list(
        "place_type", "department_id", "folder_id", "project_id", "type_id", "audience__entries__team_id"
    ):
        for spot in sources.get((kind, department or folder or project or type_id or True), ()):
            found[spot].add(team)
    return found
