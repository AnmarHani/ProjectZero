# SPDX-License-Identifier: AGPL-3.0-only

"""Giving and taking roles. Each function takes the `ch` of an open `changes.change` block."""

from django.utils import timezone

from orgdesk.core import audit
from orgdesk.core.errors import Invalid, Refused
from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    ORG_ACCESS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ACCESS_GRANT,
)
from orgdesk.org import access
from orgdesk.org import audience as audiences
from orgdesk.org.models import Grant

KEYS = ("role_id", "audience_id", "place", "permissions")
audit.register_action("grant.created", "grant", keys=KEYS)
audit.register_action("grant.revoked", "grant", keys=KEYS)

# What lets a person decide about roles in one place. `org.access.manage` does so everywhere.
DECIDES = {DEPARTMENT: DEPT_ACCESS_GRANT, PROJECT: PROJECT_ACCESS_GRANT}


def may_decide(user_id, place):
    [place_type] = place
    return access.can(user_id, ORG_ACCESS_MANAGE, {ORGANIZATION: True}) or access.can(
        user_id, DECIDES.get(place_type), place
    )


def grant(ch, role, audience, place):
    """Give everyone in the audience the role in the place, if the person who makes the change may decide that."""
    if not may_decide(ch.actor.id, place):
        raise Refused()
    return give(ch, role, audience, place)


def give(ch, role, audience, place):
    """`grant` without asking who makes the change. For what follows from something else they may do: whoever creates
    a project manages it."""
    if role.place_type not in place:
        raise Invalid("wrong_place", message_key="access.wrong_place")
    given, is_new = Grant.objects.get_or_create(
        role=role, audience=audience, revoked_at=None, **Grant.columns(place), defaults={"created_by": ch.actor}
    )
    if is_new:
        _record(ch, "grant.created", given, "after")
    return given


def revoke(ch, grant):
    if not may_decide(ch.actor.id, grant.place):
        raise Refused()
    grant.revoked_at = timezone.now()
    grant.save(update_fields=["revoked_at", "updated_at"])
    _record(ch, "grant.revoked", grant, "before")


def _record(ch, action, grant, when):
    ch.affected_users |= audiences.members(grant.audience)
    details = {
        "role_id": grant.role_id,
        "audience_id": grant.audience_id,
        "place": grant.place,
        "permissions": grant.role.permissions,
    }
    ch.audit(
        action,
        target_id=grant.id,
        department_id=grant.department_id,
        project_id=grant.project_id,
        **{when: details},
    )
