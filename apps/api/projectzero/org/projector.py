# SPDX-License-Identifier: AGPL-3.0-only

"""Keeps Plane's membership rows equal to the grants. Nothing else writes `workspace_members` and `project_members`.

Plane reads these rows on every request, so access begins and ends with them. A row is switched on and off and never
deleted: most of Plane's queries test `is_active` and not `deleted_at`, so a row that is only marked as deleted would
go on giving access.

A service account has its rows like a person, because Plane's addresses ask for them. The rows of other bots stay as
they are: they name the author of what a bot made, and nobody can sign in as a bot.
"""

from collections import defaultdict
from functools import partial

from django.db import transaction
from django.db.models import F, Min
from django.utils import timezone

from projectzero.core import notify
from projectzero.core.permissions import PROJECT
from projectzero.org import access, changes, people
from projectzero.org.workspace import the_workspace
from plane.db.models import ProjectMember, ProjectUserProperty, User, Workspace, WorkspaceMember
from plane.utils.cache import generate_cache_key, invalidate_cache_directly

# Of everyone who works here. Guard G1 refuses 20.
WORKSPACE_ROLE = 15


def project(user_ids):
    """Write the rows of these people as their grants say, in the caller's transaction.

    Every `changes.change` ends with this for the people it affected. Whatever changes access without one, such as
    switching off an account, calls it in the same transaction.
    """
    # `automatic`, so that the grants are read again and not taken from what the request has read before.
    with transaction.atomic(), changes.automatic():
        changes.wait_for_others()
        try:
            workspace = the_workspace()
        except Workspace.DoesNotExist:  # until `pz_bootstrap` has run
            return
        found = people.with_service_accounts(also_closed=True).filter(id__in=user_ids)
        user_ids = dict(found.values_list("id", "is_active"))
        active = {user_id for user_id, is_active in user_ids.items() if is_active}

        wanted = {(workspace.id, user_id): WORKSPACE_ROLE for user_id in active}
        new, _, changed = _switch(WorkspaceMember, "workspace", wanted, user_ids)
        WorkspaceMember.objects.bulk_create(
            WorkspaceMember(workspace=workspace, member_id=user_id, role=role) for (_, user_id), role in new.items()
        )

        wanted = {
            (id, user_id): there.tier
            for user_id in active
            for (place_type, id), there in access.whole(user_id).items()
            # A role reaches every project under the place where it was given; only one with a tier opens it.
            if place_type == PROJECT and there.tier
        }
        new, lost, changed_here = _switch(ProjectMember, "project", wanted, user_ids)
        _add_to_projects(workspace, new)
        for project_id, user_id in lost:
            notify.forget(user_id, place={PROJECT: project_id})

        if changed := changed | changed_here:
            transaction.on_commit(partial(_clear_lists, workspace.slug, changed), robust=True)


def reconcile():
    """Do the same for everyone. This repairs what no change of ours brought about, such as a row that Plane wrote."""
    with transaction.atomic():
        project(User.objects.values("id"))
        for model in (WorkspaceMember, ProjectMember):  # only rows of other bots are left
            model.all_objects.filter(is_active=True, deleted_at__isnull=False).update(is_active=False)


def _switch(model, place, wanted, user_ids):
    """Make the rows that these people have equal to `wanted`, {(place ID, user ID): role}. All others are switched off.

    Returns what is still missing in `wanted`, the pairs whose access ended, and the people with any difference.
    """
    rows = defaultdict(list)
    # The row that is not marked as deleted comes first. Plane's unique index allows only one.
    found = model.all_objects.filter(member__in=user_ids).order_by(F("deleted_at").desc(nulls_first=True))
    for row in found.values_list("id", place, "member", "role", "is_active", "deleted_at", named=True):
        rows[row[1:3]].append(row)

    new = {pair: role for pair, role in wanted.items() if pair not in rows}
    on, off, lost = defaultdict(list), [], set()
    changed = {user_id for _, user_id in new}
    for pair, others in rows.items():
        role = wanted.get(pair)
        if role:
            row, *others = others
            if (row.role, row.is_active, row.deleted_at) != (role, True, None):
                on[role].append(row.id)
                changed.add(row.member)
        if still_active := [row for row in others if row.is_active]:
            off += [row.id for row in still_active]
            changed.add(still_active[0].member)
            if not role:
                lost.add(pair)

    now = timezone.now()
    model.all_objects.filter(id__in=off).update(is_active=False, updated_at=now)
    for role, ids in on.items():
        model.all_objects.filter(id__in=ids).update(role=role, is_active=True, deleted_at=None, updated_at=now)
    return new, lost, changed


def _add_to_projects(workspace, new):
    """As Plane does it: with the person's display settings, which put a new project at the top of their list."""
    here = {"workspace": workspace}
    settings = ProjectUserProperty.objects.filter(user__in={user_id for _, user_id in new}, **here)
    top = dict(settings.values_list("user").annotate(Min("sort_order")))
    members, settings = [], []
    for (project_id, user_id), role in new.items():
        top[user_id] = top[user_id] - 10000 if user_id in top else 65535
        members.append(ProjectMember(project_id=project_id, member_id=user_id, role=role, **here))
        settings.append(ProjectUserProperty(project_id=project_id, user_id=user_id, sort_order=top[user_id], **here))
    ProjectMember.objects.bulk_create(members)
    # They may be there from an earlier time.
    ProjectUserProperty.objects.bulk_create(settings, ignore_conflicts=True)


def _clear_lists(slug, user_ids):
    """Plane keeps two lists of things from a person's projects for two hours."""
    for user_id in user_ids:
        for name in ("labels", "estimates"):
            key = generate_cache_key(f"/api/workspaces/{slug}/{name}/", str(user_id))
            invalidate_cache_directly(path=key, user=False)
