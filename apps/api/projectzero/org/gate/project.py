# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core import by_token, hooks
from projectzero.core.errors import NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.org.models import ProjectPlace
from plane.db.models import Project, ProjectMember

WRITE_LEVEL = 15


def check(request, decision, kwargs):
    """Let the caller through to a Plane view that names a project, or raise.

    A project that is closed to the caller looks exactly like one that does not exist. Nothing is remembered
    between requests, so lost access is lost at once.
    """
    project_id = _project_id(kwargs)
    membership = project_id and (
        ProjectMember.objects.filter(
            project_id=project_id,
            workspace__slug=kwargs["slug"],
            project__deleted_at__isnull=True,
            member_id=request.user.id,
            is_active=True,
        )
        .values_list("role", flat=True)
        .first()
    )
    if not membership or hooks.call("is_queue_project", project_id, default=False):
        raise NotFound()
    # The membership is the person's. The token may be for other places.
    if by_token.places_of(request.user.id) is not None and not hooks.call(
        "can", request.user.id, PROJECT_READ, {PROJECT: project_id}, default=False
    ):
        raise NotFound()

    # Plane lets its lowest level comment, react, attach files and save views. Our viewers change nothing.
    is_write = request.method not in ("GET", "HEAD")
    if is_write and membership < WRITE_LEVEL and not decision.write_exempt:
        raise Refused("read_only_role")
    if decision.permission and not hooks.call(
        "can", request.user.id, decision.permission, {"project": project_id}, default=False
    ):
        raise Refused()


def is_list(kwargs):
    return ProjectPlace.objects.filter(project=_project_id(kwargs), kind=ProjectPlace.Kind.LIST).exists()


def _project_id(kwargs):
    if "project_identifier" in kwargs:
        return (
            Project.objects.filter(workspace__slug=kwargs["slug"], identifier__iexact=kwargs["project_identifier"])
            .values_list("id", flat=True)
            .first()
        )
    # Only `projects/<uuid:pk>/` names its project `pk`. Elsewhere `pk` is something inside the project.
    return kwargs.get("project_id") or kwargs.get("pk")
