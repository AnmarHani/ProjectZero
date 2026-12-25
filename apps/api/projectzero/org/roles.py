# SPDX-License-Identifier: AGPL-3.0-only

"""`create_role` and `update_role` take the `ch` of an open `changes.change` block."""

from projectzero.core import audit, i18n
from projectzero.core.errors import Conflict, Invalid, Refused
from projectzero.core.permissions import BUILTIN_ROLES, CATALOGUE, ORG_ADMINS_MANAGE, PROJECT_READ, tier_of
from projectzero.org import audience, changes
from projectzero.org.access import limits
from projectzero.org.models import Audience, Role

audit.register_action("role.created", "role", keys=("permissions",))
audit.register_action("role.changed", "role", keys=("permissions",))


def seed(**kwargs):
    """Run after every migration, so the built-in roles always follow the catalogue."""
    with changes.automatic():
        for key, role in BUILTIN_ROLES.items():
            values = {
                "name_en": i18n.t(f"access.{key}", "en"),
                "name_ar": i18n.t(f"access.{key}", "ar"),
                "tier": role.tier,
                "permissions": sorted(role.keys),
                "is_builtin": True,
            }
            # Matches the partial unique index, also after a test database is flushed.
            create = values | {"id": "78fe580f-6360-4c84-9000-71701cb3e775"} if key == "owner" else values
            Role.objects.update_or_create(key=key, defaults=values, create_defaults=create)


def builtin(key):
    return Role.objects.get(key=key)


def create_role(ch, *, permissions=(), name_en="", name_ar=""):
    """A role has no kind of place, and its level in Plane follows from its keys."""
    keys = _all_keys(permissions)
    role = Role(tier=tier_of(keys), permissions=keys, name_en=name_en, name_ar=name_ar)
    limits.check_role(ch.actor, role, keys)
    role.save()
    ch.audit("role.created", target_id=role.id, after={"permissions": keys})
    return role


def update_role(ch, role, **values):
    """`values` are any arguments of `create_role`."""
    if role.is_builtin:
        raise Conflict("builtin_role", message_key="access.builtin_role")
    if not limits.may_change(ch.actor.id, role):
        raise Refused()
    before = role.permissions
    chosen = values.pop("permissions", before)
    for name, value in values.items():
        setattr(role, name, value)
    role.permissions = _all_keys(chosen)
    role.tier = tier_of(role.permissions)
    limits.check_role(ch.actor, role, set(role.permissions) - set(before))
    role.save(update_fields=["name_en", "name_ar", "tier", "permissions", "updated_at"])
    if role.permissions != before:
        given_to = Audience.objects.filter(grants__role=role, grants__revoked_at=None)
        ch.affected_users |= audience.reached(*given_to)
    ch.audit("role.changed", target_id=role.id, before={"permissions": before}, after={"permissions": role.permissions})


def _all_keys(chosen):
    """The chosen permissions, and `project.read` with any other project key: nothing in a project can be done
    without reading it, and the level that the role gives brings it in Plane anyway."""
    if wrong := set(chosen) - (CATALOGUE.keys() - {ORG_ADMINS_MANAGE}):
        raise Invalid("wrong_permission", {"permissions": sorted(wrong)}, message_key="access.wrong_permission")
    keys = set(chosen)
    if tier_of(keys):
        keys.add(PROJECT_READ)
    if not keys:
        raise Invalid(details={"fields": {"permissions": ["required"]}})
    return sorted(keys)
