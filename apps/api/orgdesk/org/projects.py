# SPDX-License-Identifier: AGPL-3.0-only

"""A new project or list in its place: the one function of Plane's New project window and of a Project template
(design 11.14, the table of writers). The caller has checked that the person may add it there (6.7)."""

from orgdesk.core import audit
from orgdesk.core.permissions import PROJECT
from orgdesk.items import second_names
from orgdesk.org import access, audience, grants, placement, roles
from orgdesk.org.models import ProjectPlace
from plane.app.serializers import ProjectSerializer
from plane.db.models import DEFAULT_STATES, State

audit.register_action("project.created", "project", keys=("department", "folder", "kind"))

TRIAGE = next(state for state in DEFAULT_STATES if state["group"] == "triage")


class NotMade(Exception):
    """Plane's serializer refused the project; `errors` are its own, which its window reads."""

    def __init__(self, errors):
        super().__init__("not_made")
        self.errors = errors


def create(ch, workspace, data, *, kind, department_id=None, folder=None, states=None, where=None):
    """The project, made inside the change `ch` as its actor, with its states, its place, and a grant of Manager for the
    actor and the lead. `states` are `[{name, name_ar, color, group, default}]`; without them Plane's five are made."""
    body = ProjectSerializer(data=data, context={"workspace_id": workspace.id})
    if not body.is_valid():
        raise NotMade(body.errors)
    # Every project is secret, whatever the body says. Plane copies the time zone from the workspace.
    fixed = {"cycle_view": False, "module_view": False} if kind == ProjectPlace.Kind.LIST else {}
    project = body.save(network=0, guest_view_all_features=True, **fixed)
    if department_id or kind == ProjectPlace.Kind.LIST:
        placement.put(ProjectPlace(project=project, kind=kind), department_id, folder)
    placement.touch(ch, {PROJECT: project.id})
    _states(project, workspace, ch.actor, states)
    # As in Plane, whoever is chosen to lead the project manages it too, unless a place above makes them its
    # Manager already (design 6.2).
    manager = roles.builtin("manager")
    for user_id in {ch.actor.id, project.project_lead_id} - {None}:
        if manager.id not in access.roles_at(user_id, {PROJECT: project.id}):
            only_them = audience.make([{"kind": "person", "id": user_id}])
            grants.give(ch, manager, only_them, {PROJECT: project.id})
    about = {"target_id": project.id, "target_ref": project.identifier, "project_id": project.id}
    ch.audit("project.created", **about, after=where)
    return project


def _states(project, workspace, actor, states):
    rows, seen = [], set()
    for row in states or []:
        # Plane allows one state of a name in a project.
        if (name := row["name"].strip().lower()) and name not in seen:
            seen.add(name)
            rows.append(row)
    if not any(row["group"] != "triage" for row in rows):
        State.objects.bulk_create(
            State(**state, project=project, workspace=workspace, created_by=actor) for state in DEFAULT_STATES
        )
        return
    if not any(row["group"] == "triage" for row in rows):
        rows.append(TRIAGE)
    default = next((row for row in rows if row.get("default") and row["group"] != "triage"), None)
    default = default or next(row for row in rows if row["group"] != "triage")
    colors = {state["group"]: state["color"] for state in DEFAULT_STATES}
    # Plane has no group for blocked work yet (FR-37.1): it is work that has started.
    groups = {"blocked": "started"}
    made = State.objects.bulk_create(
        State(
            name=row["name"].strip(),
            color=row.get("color") or colors[groups.get(row["group"], row["group"])],
            group=groups.get(row["group"], row["group"]),
            default=row is default,
            sequence=15000 + 10000 * position,
            project=project,
            workspace=workspace,
            created_by=actor,
        )
        for position, row in enumerate(rows)
    )
    for row, state in zip(rows, made, strict=True):
        if (row.get("name_ar") or "").strip():
            second_names.put(state, row["name_ar"].strip())
