# SPDX-License-Identifier: AGPL-3.0-only

from datetime import timedelta

from django.utils import timezone

from orgdesk.core.permissions import CATALOGUE
from orgdesk.org import audience, changes, projector, roles
from orgdesk.org.models import Grant, ItemAccess, Role

ORG = {"organization": True}
EVERYONE = {"kind": "everyone"}


def give(who, role, place):
    """`give(sara, "member", {"project": id})`: what a grant leaves, with the memberships in Plane that follow from it.
    Nothing is asked and nothing is recorded.

    Instead of a person, `who` may be the entries of an audience. Instead of the key of a built-in role, `role` may be
    a role, or a list of permissions for a new role with exactly these.
    """
    entries = who if isinstance(who, list) else [{"kind": "person", "id": who.id}]
    with changes.automatic():
        if isinstance(role, str):
            role = roles.builtin(role)
        elif isinstance(role, list):
            [place_type] = place
            tier = max([CATALOGUE[key].tier or 5 for key in role]) if place_type == "project" else None
            role = Role.objects.create(name_en="Test", place_type=place_type, permissions=role, tier=tier)
        grant = Grant.objects.create(role=role, audience=audience.make(entries), **Grant.columns(place))
    projector.project(audience.members(grant.audience))
    return grant


def lend(who, issue_id, until=timedelta(hours=1), **values):
    """What emergency access leaves: the right to use it, which must last as long, and the row for one item."""
    give(who, ["org.emergency.use"], ORG)
    with changes.automatic():
        return ItemAccess.objects.create(
            **{"issue_id": issue_id, "user": who, "reason": "x", "expires_at": timezone.now() + until, **values}
        )


def take(grant):
    """What revoking a grant leaves."""
    with changes.automatic():
        Grant.objects.filter(id=grant.id).update(revoked_at=timezone.now())
    projector.project(audience.members(grant.audience))
