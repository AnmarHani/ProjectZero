# SPDX-License-Identifier: AGPL-3.0-only

"""Giving and taking roles. Each function takes the `ch` of an open `changes.change` block."""

from django.db.models import Prefetch
from django.utils import timezone

from orgdesk.core import audit, i18n
from orgdesk.core.errors import Invalid, Refused
from orgdesk.core.permissions import ORGANIZATION
from orgdesk.org import audience as audiences
from orgdesk.org.access import limits
from orgdesk.org.models import Department, Grant, Group, Role

KEYS = ("role_id", "audience_id", "place", "permissions")
audit.register_action("grant.created", "grant", keys=KEYS)
audit.register_action("grant.revoked", "grant", keys=KEYS)


def with_names(grants):
    """These grants with the names to show, the oldest first. The same few queries for any number of them."""
    locale = i18n.current_locale()
    return (
        grants.select_related("created_by")
        .prefetch_related(
            Prefetch("role", Role.objects.labelled(locale)),
            "audience__entries__user",
            Prefetch("audience__entries__group", Group.objects.labelled(locale)),
            Prefetch("audience__entries__department", Department.objects.labelled(locale)),
        )
        .order_by("created_at", "id")
    )


def grant(ch, role, audience, place):
    """Give everyone in the audience the role in the place, if the person who makes the change may give it there."""
    limits.check_grant(ch.actor, role, place)
    return give(ch, role, audience, place)


def give(ch, role, audience, place):
    """`grant` without asking who makes the change. For what follows from something else they may do: whoever creates
    a project manages it."""
    if role.place_type not in place:
        raise Invalid("wrong_place", message_key="access.wrong_place")
    if ORGANIZATION in place and audience.entries.exclude(kind=audiences.Kind.PERSON).exists():
        raise Invalid("org_role_needs_named_people", message_key="access.org_role_needs_named_people")
    given, is_new = Grant.objects.get_or_create(
        role=role, audience=audience, revoked_at=None, **Grant.columns(place), defaults={"created_by": ch.actor}
    )
    if is_new:
        _record(ch, "grant.created", given, "after")
    return given


def revoke(ch, grant):
    if not limits.may_decide(ch.actor.id, grant.place):
        raise Refused()
    _revoke(ch, grant)


def revoke_by_name(ch, user_id, place, keep=None):
    """Take from a person every role in the place that names them, except the grant `keep`. Returns how many.

    Whoever is named together with them keeps the role. What they have through a group or a department stays.
    """
    if not limits.may_decide(ch.actor.id, place):
        raise Refused()
    named = Grant.objects.filter(audience__entries__user=user_id, revoked_at=None, **Grant.columns(place))
    taken = [grant for grant in named if grant != keep]
    for grant in taken:
        _revoke(ch, grant)
        if others := audiences.without(grant.audience, user_id):
            give(ch, grant.role, others, place)
    return len(taken)


def _revoke(ch, grant):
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
