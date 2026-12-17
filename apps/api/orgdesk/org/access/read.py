# SPDX-License-Identifier: AGPL-3.0-only

from typing import NamedTuple

from django.db.models import Q
from django.utils import timezone

from orgdesk.core.errors import Invalid
from orgdesk.core.permissions import CATALOGUE, ORG_EMERGENCY_USE, ORGANIZATION, PROJECT, PROJECT_READ
from orgdesk.org import audience, changes, people
from orgdesk.org.access import places
from orgdesk.org.models import Grant, ItemAccess
from plane.db.models import Issue


class Held(NamedTuple):
    permissions: frozenset = frozenset()
    # The highest level in Plane among the person's roles in a project.
    tier: int = 0
    # Their IDs.
    roles: frozenset = frozenset()


@changes.once_per_request
def held(user_id):
    """{(place type, ID): Held} for every place where the person has a role. The organization has the ID True."""
    return by_place(live_grants().filter(audience__in=audience.audiences_of(user_id)))


def live_grants():
    """Those that count. A grant in a deleted project or in the queue of a department gives nothing."""
    return Grant.objects.filter(Q(project=None) | Q(project__in=places.projects()), revoked_at=None)


def by_place(grants):
    """What these grants give together, in the form of `held`."""
    found = {}
    for grant in grants.select_related("role"):
        place = places.key(grant.place)
        before = found.get(place, Held())
        keys = conferred(grant.role, place[0])
        found[place] = Held(
            before.permissions | keys, max(before.tier, grant.role.tier or 0), before.roles | {grant.role_id}
        )
    return found


def conferred(role, place_type):
    """A permission means something only in its own kind of place, whatever the role says."""
    return {key for key in role.permissions if key in CATALOGUE and CATALOGUE[key].place_type == place_type}


def _at(user_id, place):
    try:
        there = places.key(places.given(place))
    except Invalid:
        return Held()
    return held(user_id).get(there, Held())


def permissions(user_id, place):
    """The union over the person's grants in the place. No grant takes anything away."""
    return _at(user_id, place).permissions


def can(user_id, permission, place):
    return permission in permissions(user_id, place)


def tier(user_id, project_id):
    """The person's level in Plane for this project: 20, 15, 5, or 0 without a role there."""
    return _at(user_id, {PROJECT: project_id}).tier


def roles_at(user_id, place):
    """The IDs of the roles that the person holds in this very place."""
    return set(_at(user_id, place).roles)


def places_with(user_id, permission):
    """Every place where the person holds the permission."""
    return [{place_type: id} for (place_type, id), there in held(user_id).items() if permission in there.permissions]


def holders(permission, place):
    """The IDs of everyone who holds the permission in the place."""
    grants = live_grants().filter(role__permissions__contains=[permission], **Grant.columns(place))
    return audience.members(*grants.values_list("audience_id", flat=True))


def everything(user_id):
    """The person's permissions by place, only where they have a role."""
    found = {ORGANIZATION: set(), "departments": {}, "projects": {}}
    for (place_type, id), there in held(user_id).items():
        if place_type == ORGANIZATION:
            found[ORGANIZATION] = set(there.permissions)
        else:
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
    return found if len(found) == len(issue_ids) else found | _queue_rule(user_id, issue_ids)


def _queue_rule(user_id, issue_ids):
    return set()


def register_queue_rule(fn):
    """`fn(user_id, issue_ids)` returns the IDs of those requests that the person may read. `orgdesk.req` has the rule,
    which this app may not import. Until it is there, nobody reads a request."""
    global _queue_rule
    _queue_rule = fn
    return fn


def emergency_access(user_id):
    """What the person opened with a reason. It ends early when they lose the right to open anything that way."""
    if not can(user_id, ORG_EMERGENCY_USE, {ORGANIZATION: True}):
        return ItemAccess.objects.none()
    return ItemAccess.objects.filter(user=user_id, user__in=people.active(), expires_at__gt=timezone.now())
