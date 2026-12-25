# SPDX-License-Identifier: AGPL-3.0-only

"""The queue of a department: the project in Plane that holds its requests.

It has no members and never gets any (guard G3), so nothing of Plane's shows what is in it. Only our own addresses do,
each asking who may open the request.
"""

from projectzero.core import hooks, i18n
from projectzero.core.errors import Conflict
from projectzero.core.models import OrgSettings
from projectzero.org import changes
from projectzero.org.access.places import is_queue_project
from projectzero.org.models import Department
from projectzero.org.workspace import the_workspace
from projectzero.req.models import Status
from plane.db.models import DEFAULT_STATES, Project, ProjectIdentifier, State, StateGroup, Workspace

# The standard statuses in the order of a request's life, and what each of them is to Plane.
GROUPS = {
    Status.Standard.DRAFT: StateGroup.BACKLOG,
    Status.Standard.WAITING_FOR_APPROVAL: StateGroup.BACKLOG,
    Status.Standard.CHANGES_REQUESTED: StateGroup.BACKLOG,
    Status.Standard.OPEN: StateGroup.UNSTARTED,
    Status.Standard.IN_PROGRESS: StateGroup.STARTED,
    Status.Standard.WAITING_FOR_REQUESTER: StateGroup.STARTED,
    Status.Standard.RESOLVED: StateGroup.COMPLETED,
    Status.Standard.CLOSED: StateGroup.COMPLETED,
    Status.Standard.REJECTED: StateGroup.CANCELLED,
    Status.Standard.CANCELLED: StateGroup.CANCELLED,
}
COLORS = {state["group"]: state["color"] for state in DEFAULT_STATES}

hooks.register("is_queue_project", is_queue_project)


def ensure(department):
    """The department's queue project, made if there is none. Call it inside an open `changes.change` block."""
    changes.require()
    department.refresh_from_db(fields=["queue_project"])
    if department.queue_project:
        return department.queue_project

    workspace, code = the_workspace(), department.code
    if Project.objects.filter(workspace=workspace, identifier=code).exists():
        raise Conflict("code_taken", {"code": code}, message_key="queues.code_taken")
    name = i18n.label(department.name_en, department.name_ar, "en")
    project = Project(
        workspace=workspace,
        identifier=code,
        # Plane allows each name once, and no project of people has brackets in its name. So a project and a department
        # may be called the same.
        name=f"{name[:240]} ({code})",
        network=0,
        cycle_view=False,
        module_view=False,
        issue_views_view=False,
        page_view=False,
        intake_view=False,
        timezone=OrgSettings.get().timezone,
    )
    by = {"created_by_id": workspace.owner_id}
    project.save(**by)
    # A project that had this code before and has another one now still has the row.
    ProjectIdentifier.objects.update_or_create(workspace=workspace, name=code, defaults={"project": project, **by})

    states = State.objects.bulk_create(
        State(
            project=project,
            workspace=workspace,
            name=i18n.t(f"queues.status.{standard}", "en"),
            color=COLORS[group],
            group=group,
            sequence=position * 15000,
            default=standard == Status.Standard.DRAFT,
            **by,
        )
        for position, (standard, group) in enumerate(GROUPS.items(), 1)
    )
    Status.objects.bulk_create(
        Status(
            department=department,
            standard=standard,
            name_en=state.name,
            name_ar=i18n.t(f"queues.status.{standard}", "ar"),
            state=state,
            is_system=True,
            position=position,
        )
        for position, (standard, state) in enumerate(zip(GROUPS, states, strict=True), 1)
    )
    department.queue_project = project
    department.save(update_fields=["queue_project", "updated_at"])
    return project


@changes.before_commit
def ensure_missing(ch):
    """A department and its queue are saved together, or neither is.

    An older department gets its queue with the next change of anything. If a project has its code, that change is not
    refused: it may take away somebody's access. `pz_queues` says which departments still wait.
    """
    if not Workspace.objects.exists():  # until `pz_bootstrap` has run
        return
    for department in Department.objects.filter(queue_project=None):
        try:
            ensure(department)
        except Conflict:
            if department.created_at >= ch.started_at:
                raise


def status(department_id, standard):
    """The department's own status for a standard one, with the name it has there."""
    return Status.objects.get(department=department_id, standard=standard, is_system=True)


def number(issue):
    """What people call a request: IT-142."""
    return f"{issue.project.identifier}-{issue.sequence_id}"
