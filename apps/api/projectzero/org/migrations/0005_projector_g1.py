# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations
from django.db.models import Exists, OuterRef

from projectzero.org.guards import apply_sql, revert_sql

# Plane's levels in a project -> our built-in roles.
ROLES = {20: "project_manager", 15: "member", 5: "viewer"}


def give_members_their_role(apps, schema_editor):
    """From now on a membership follows from a grant. Whoever is in a project gets one, so that they stay in it."""
    Role, Audience, AudienceEntry, Grant = (
        apps.get_model("pz_org", name) for name in ("Role", "Audience", "AudienceEntry", "Grant")
    )
    roles = {}
    for level, key in ROLES.items():
        # `projectzero.org.roles.seed` completes them when all migrations are done. A role has had no kind of place since
        # `pz_req.0007_one_rule`; a test runs this with the tables of today.
        values = {"tier": level, "permissions": [], "name_en": key, "is_builtin": True}
        if any(field.name == "place_type" for field in Role._meta.fields):
            values["place_type"] = "project"
        roles[level] = Role.objects.get_or_create(key=key, defaults=values)[0]

    members = apps.get_model("db", "ProjectMember")._base_manager.filter(
        is_active=True, deleted_at=None, project__deleted_at=None, member__is_bot=False
    )
    others = AudienceEntry.objects.filter(audience=OuterRef("audience")).exclude(id=OuterRef("id"))
    for project_id, user_id, level in members.values_list("project", "member", "role"):
        only_them = AudienceEntry.objects.filter(~Exists(others), user=user_id).first()
        if only_them is None:
            only_them = AudienceEntry.objects.create(audience=Audience.objects.create(), kind="person", user_id=user_id)
        Grant.objects.get_or_create(
            role=roles[level],
            audience_id=only_them.audience_id,
            place_type="project",
            project_id=project_id,
            revoked_at=None,
        )


def make_admins_members(apps, schema_editor):
    """Bots too. `_base_manager` also reaches rows that Plane only marked as deleted."""
    apps.get_model("db", "WorkspaceMember")._base_manager.filter(role__gte=20).update(role=15)


def add_guard(apps, schema_editor):
    apply_sql(schema_editor, "guard_g1")


def remove_guard(apps, schema_editor):
    revert_sql(schema_editor, "guard_g1")


class Migration(migrations.Migration):
    dependencies = [("pz_org", "0004_roles_grants")]
    operations = [
        migrations.RunPython(give_members_their_role, migrations.RunPython.noop),
        migrations.RunPython(make_admins_members, migrations.RunPython.noop),
        migrations.RunPython(add_guard, remove_guard),
    ]
