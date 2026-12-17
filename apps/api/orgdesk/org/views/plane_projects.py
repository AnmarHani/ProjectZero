# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import audit
from orgdesk.core.permissions import PROJECT
from orgdesk.core.views import OdAPIView
from orgdesk.org import audience, changes, grants, placement, roles
from orgdesk.org.models import ProjectPlace
from orgdesk.org.views.places import Place
from plane.app.serializers import ProjectListSerializer, ProjectSerializer
from plane.app.views.project.base import ProjectIdentifierEndpoint, ProjectViewSet
from plane.db.models import DEFAULT_STATES, State, Workspace

audit.register_action("project.created", "project", keys=("department", "folder", "kind"))


class NewPlace(Place):
    kind = serializers.ChoiceField(ProjectPlace.Kind.choices, default=ProjectPlace.Kind.PROJECT)


class ProjectCreateView(OdAPIView, ProjectViewSet):
    """Plane's list of projects, and a new project or list in its place, with a grant behind each of its members."""

    access_rule = "signed_in"
    write_rule = "custom"

    def create(self, request, slug):
        workspace = get_object_or_404(Workspace, slug=slug)
        where = NewPlace(data=request.data if isinstance(request.data, dict) else {})
        where.is_valid(raise_exception=True)
        where = where.validated_data
        kind, department_id = where["kind"], where["department"]
        body = ProjectSerializer(data=request.data, context={"workspace_id": workspace.id})

        with changes.change(request.user) as ch:
            word = f"add_{kind}" if department_id else "add_project"
            folder = placement.check_add(request.user.id, word, department_id, where["folder"])
            if not body.is_valid():
                # Plane's window looks for its own codes in here.
                return Response(body.errors, status=400)
            # Every project is secret, whatever the body says. Plane copies the time zone from the workspace.
            fixed = {"cycle_view": False, "module_view": False} if kind == ProjectPlace.Kind.LIST else {}
            project = body.save(network=0, guest_view_all_features=True, **fixed)
            if department_id or kind == ProjectPlace.Kind.LIST:
                placement.put(ProjectPlace(project=project, kind=kind), department_id, folder)
            State.objects.bulk_create(
                State(**state, project=project, workspace=workspace, created_by=request.user)
                for state in DEFAULT_STATES
            )
            # As in Plane, whoever is chosen to lead the project manages it too.
            for user_id in {request.user.id, project.project_lead_id} - {None}:
                only_them = audience.make([{"kind": "person", "id": user_id}])
                grants.give(ch, roles.builtin("project_manager"), only_them, {PROJECT: project.id})
            about = {"target_id": project.id, "target_ref": project.identifier, "project_id": project.id}
            ch.audit("project.created", **about, after=where)
        return Response(ProjectListSerializer(self.get_queryset().get(id=project.id)).data, status=201)


class ProjectIdentifierView(OdAPIView, ProjectIdentifierEndpoint):
    """Whether a project has this code. Plane also says which one."""

    access_rule = "signed_in"
    http_method_names = ["get", "head", "options"]  # no page of Plane calls DELETE

    def get(self, request, slug):
        answer = super().get(request, slug=slug)
        answer.data.pop("identifiers", None)
        return answer
