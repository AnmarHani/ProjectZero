# SPDX-License-Identifier: AGPL-3.0-only

from typing import NamedTuple

from django.db.models import Q
from django.utils import timezone

from orgdesk.core.errors import Invalid
from orgdesk.core.permissions import CATALOGUE, ORGANIZATION, PROJECT, PROJECT_READ
from orgdesk.org import audience, changes, people
from orgdesk.org.access import places
from orgdesk.org.models import Grant, ItemAccess
from plane.db.models import Issue


class Held(NamedTuple):
    permissions: frozenset = frozenset()
    # The highest level in Plane among the person's roles in a project.
    tier: int = 0


@changes.once_per_request
def held(user_id):
    """{(place type, ID): Held} for every place where the person has a role. The organization has the ID True."""
    grants = Grant.objects.filter(
        Q(project=None) | Q(project__in=places.projects()),
        audience__in=audience.audiences_of(user_id),
        revoked_at=None,
    ).select_related("role")
    found = {}
    for grant in grants:
        [place] = grant.place.items()
        before = found.get(place, Held())
        # A permission means something only in its own kind of place, whatever the role says.
        keys = {key for key in grant.role.permissions if key in CATALOGUE and CATALOGUE[key].place_type == place[0]}
        found[place] = Held(before.permissions | keys, max(before.tier, grant.role.tier or 0))
    return found


def _at(user_id, place):
    try:
        [place] = places.parse(place).items()
    except Invalid:
        return Held()
    return held(user_id).get(place, Held())


def permissions(user_id, place):
    """The union over the person's grants in the place. No grant takes anything away."""
    return _at(user_id, place).permissions


def can(user_id, permission, place):
    return permission in permissions(user_id, place)


def tier(user_id, project_id):
    """The person's level in Plane for this project: 20, 15, 5, or 0 without a role there."""
    return _at(user_id, {PROJECT: project_id}).tier


def places_with(user_id, permission):
    """Every place where the person holds the permission."""
    return [{place_type: id} for (place_type, id), there in held(user_id).items() if permission in there.permissions]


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


def visible_issue_ids(user_id, issue_ids):
    """The IDs of those items that the person may read, through a role in the project or through emergency access."""
    readable = [place[PROJECT] for place in places_with(user_id, PROJECT_READ)]
    emergency = ItemAccess.objects.filter(user=user_id, user__in=people.active(), expires_at__gt=timezone.now())
    found = Issue.objects.filter(
        Q(project__in=readable) | Q(id__in=emergency.values("issue")), id__in=issue_ids, project__deleted_at=None
    )
    return set(found.values_list("id", flat=True))
