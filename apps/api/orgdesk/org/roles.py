# SPDX-License-Identifier: AGPL-3.0-only

"""`create_role` and `update_role` take the `ch` of an open `changes.change` block."""

from orgdesk.core import audit, i18n
from orgdesk.core.errors import Conflict, Invalid
from orgdesk.core.permissions import BUILTIN_ROLES, CATALOGUE, PROJECT
from orgdesk.org import audience, changes
from orgdesk.org.access import limits
from orgdesk.org.models import Audience, Role

audit.register_action("role.created", "role", keys=("permissions",))
audit.register_action("role.changed", "role", keys=("permissions",))


def seed(**kwargs):
    """Run after every migration, so the built-in roles always follow the catalogue."""
    with changes.automatic():
        for key, (place_type, tier, keys) in BUILTIN_ROLES.items():
            values = {
                "name_en": i18n.t(f"access.{key}", "en"),
                "name_ar": i18n.t(f"access.{key}", "ar"),
                "place_type": place_type,
                "tier": tier,
                "permissions": sorted(keys),
                "is_builtin": True,
            }
            Role.objects.update_or_create(key=key, defaults=values)


def builtin(key):
    return Role.objects.get(key=key)


def create_role(ch, *, place_type, permissions=(), tier=None, name_en="", name_ar=""):
    keys = _all_keys(place_type, tier, permissions)
    role = Role(place_type=place_type, tier=tier, permissions=keys, name_en=name_en, name_ar=name_ar)
    limits.check_role(ch.actor, role, keys)
    role.save()
    ch.audit("role.created", target_id=role.id, after={"permissions": keys})
    return role


def update_role(ch, role, **values):
    """`values` are any arguments of `create_role`, except the place type, which never changes."""
    if role.is_builtin:
        raise Conflict("builtin_role", message_key="access.builtin_role")
    before = role.permissions
    chosen = values.pop("permissions", [key for key in before if not CATALOGUE[key].tier])
    for name, value in values.items():
        setattr(role, name, value)
    role.permissions = _all_keys(role.place_type, role.tier, chosen)
    limits.check_role(ch.actor, role, set(role.permissions) - set(before))
    role.save(update_fields=["name_en", "name_ar", "tier", "permissions", "updated_at"])
    if role.permissions != before:
        given_to = Audience.objects.filter(grants__role=role, grants__revoked_at=None)
        ch.affected_users |= audience.members(*given_to)
    ch.audit("role.changed", target_id=role.id, before={"permissions": before}, after={"permissions": role.permissions})


def _all_keys(place_type, tier, chosen):
    """The chosen permissions and, for a project role, those that its level brings."""
    if (tier is None) == (place_type == PROJECT):
        raise Invalid(details={"fields": {"tier": ["required" if tier is None else "invalid"]}})
    possible = {
        key: permission.tier
        for key, permission in CATALOGUE.items()
        if permission.place_type == place_type and (permission.tier or 0) <= (tier or 0)
    }
    if wrong := set(chosen) - possible.keys():
        raise Invalid("wrong_permission", {"permissions": sorted(wrong)}, message_key="access.wrong_permission")
    keys = {*chosen, *(key for key, needs_level in possible.items() if needs_level)}
    if not keys:
        raise Invalid(details={"fields": {"permissions": ["required"]}})
    return sorted(keys)
