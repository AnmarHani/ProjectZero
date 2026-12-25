# SPDX-License-Identifier: AGPL-3.0-only

"""Nobody gives what they do not hold themselves, whether by a grant, a membership or a change to a role.

What a person holds in a place is asked of `Held.flowing`: a role given on a department gives what its keys do
further down, so a Manager of a department may give Editor on it although `project.items.write` acts on no department.
Who holds `org.access.manage` is the exception: they give ordinary roles, and `reach` asks them for a reason when they
give it to themselves.
"""

from collections import defaultdict

from projectzero.core.errors import Invalid, Refused
from projectzero.core.permissions import (
    ADMIN,
    CATALOGUE,
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    DEPT_REQUESTS_READ_ALL,
    DEPT_TYPES_MANAGE,
    FOLDER,
    KINDS,
    ON_THE_ORGANIZATION,
    ORG_ACCESS_MANAGE,
    ORG_ADMINS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ACCESS_GRANT,
    TYPE,
    TYPE_REQUESTS_READ,
)
from projectzero.org.access import places, read
from projectzero.org.models import AudienceEntry

# What lets a person decide about roles in one place. `org.access.manage` does so everywhere.
DECIDES = {
    DEPARTMENT: DEPT_ACCESS_GRANT,
    FOLDER: DEPT_ACCESS_GRANT,
    TYPE: DEPT_ACCESS_GRANT,
    PROJECT: PROJECT_ACCESS_GRANT,
}
# Kind of place -> the kinds that it is or may hold.
UNDER = {
    ORGANIZATION: set(KINDS),
    DEPARTMENT: {DEPARTMENT, FOLDER, PROJECT, TYPE},
    FOLDER: {FOLDER, PROJECT, TYPE},
    PROJECT: {PROJECT},
    TYPE: {TYPE},
}


def may_decide(user_id, place):
    [place_type] = place
    return _decides_everywhere(user_id) or place_type in DECIDES and read.can(user_id, DECIDES[place_type], place)


def may_change(user_id, role):
    """Ownership changes only by transfer. Only the Owner may give or take Admin."""
    if role.key == "owner" or ORG_ADMINS_MANAGE in role.permissions:
        return False
    if role.key == "admin" or ADMIN <= keys_of(role):
        return read.can(user_id, ORG_ADMINS_MANAGE, {ORGANIZATION: True})
    return True


def check_grant(actor, role, place):
    if not may_change(actor.id, role) or not may_decide(actor.id, place):
        raise Refused()
    there = places.key(places.parse(place))
    if missing := _missing(actor, {there: keys_of(role)}):
        raise Refused(
            "cannot_grant_more_than_you_hold",
            {"permissions": sorted(missing)},
            message_key="access.cannot_grant_more_than_you_hold",
        )


def check_place(role, audience, place):
    """What may be given where, whoever gives it. Nothing given on the organization opens a request or
    manages a place, and what runs the organization goes to named people only. `audience` None is one person."""
    keys = keys_of(role)
    [kind] = place
    targets = UNDER[kind]
    if kind == FOLDER and places.tree().parent.get(places.key(places.given(place))) == places.ROOT:
        # Organization folders can contain projects and lists only. A role solely for routing
        # requests or managing their types would give the recipient nothing here.
        targets = targets - {TYPE}
        keys.discard(DEPT_TYPES_MANAGE)
    if not any(CATALOGUE[key].acts_on & targets for key in keys):
        raise Invalid("wrong_place", message_key="access.wrong_place")
    if ORGANIZATION in place and not keys <= ON_THE_ORGANIZATION:
        raise Invalid("not_on_the_organization", message_key="access.not_on_the_organization")
    if keys & ADMIN and audience and audience.entries.exclude(kind=AudienceEntry.Kind.PERSON).exists():
        raise Invalid("admin_needs_named_people", message_key="access.admin_needs_named_people")


def may_give(actor_id, role, place):
    """Whether `check_place` and `check_grant` would let the actor give the role in the place, to named people."""
    try:
        check_place(role, None, place)
    except Invalid:
        return False
    return may_change(actor_id, role) and (
        _decides_everywhere(actor_id) or keys_of(role) <= _holds(actor_id, places.key(place))
    )


def check_membership(actor, team_or_department):
    kind, id = team_or_department._meta.model_name, team_or_department.id
    if _missing(actor, conferred_by(kind, id)):
        # Which permissions and where is not for everybody to know who may change the members.
        raise Refused("confers_more_than_you_hold", {kind: str(id)}, message_key="access.confers_more_than_you_hold")


def check_role(actor, role, added):
    """A permission that is written into a role reaches everyone who has the role, in each place where it was given.
    One that acts on the organization only ever acts there, so the author holds it there before anybody has the role."""
    if not may_change(actor.id, role):
        raise Refused()
    grants = read.live_grants().filter(role=role)
    where = {places.key(grant.place) for grant in grants}
    given = dict.fromkeys(where, set(added))
    if of_the_organization := {key for key in added if ORGANIZATION in CATALOGUE[key].acts_on}:
        given[places.ROOT] = given.get(places.ROOT, set()) | of_the_organization
    if (ORGANIZATION, True) in where and not keys_of(role) <= ON_THE_ORGANIZATION:
        raise Invalid("not_on_the_organization", message_key="access.not_on_the_organization")
    if set(added) & ADMIN and grants.filter(audience__entries__kind__in=_NOT_BY_NAME).exists():
        raise Invalid("admin_needs_named_people", message_key="access.admin_needs_named_people")
    if missing := _missing(actor, given):
        raise Refused(
            "cannot_grant_more_than_you_hold",
            {"permissions": sorted(missing)},
            message_key="access.role_holds_more_than_you",
        )


_NOT_BY_NAME = [kind for kind in AudienceEntry.Kind.values if kind != AudienceEntry.Kind.PERSON]


def conferred_by(kind, id):
    """{place of a grant: the keys of its role} for the grants that name a "team" or a "department". Each member holds
    them there and under it."""
    found = defaultdict(set)
    for grant in read.live_grants().filter(**{f"audience__entries__{kind}": id}).select_related("role"):
        found[places.key(grant.place)] |= keys_of(grant.role)
    return found


def keys_of(role):
    return {key for key in role.permissions if key in CATALOGUE}


def _missing(actor, given):
    """What the actor does not hold of `given`, the permissions by place. Who reads every request of a type may let
    others read them."""
    if _decides_everywhere(actor.id):
        return set()
    return set().union(*(keys - _holds(actor.id, place) for place, keys in given.items()))


def _holds(user_id, place):
    return may_pass_on(read.held(user_id), place)


def may_pass_on(held, place):
    """The keys that somebody with `held` may give in the place."""
    holds = set(held.get(place, read.Held()).flowing)
    if DEPT_REQUESTS_READ_ALL in holds:
        holds.add(TYPE_REQUESTS_READ)
    return holds


def _decides_everywhere(user_id):
    return read.can(user_id, ORG_ACCESS_MANAGE, {ORGANIZATION: True})
