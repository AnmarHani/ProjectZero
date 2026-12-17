# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework.response import Response

from orgdesk.core import audit
from orgdesk.core.permissions import ORG_PROJECT_CREATE, PROJECT
from orgdesk.core.views import OdAPIView
from orgdesk.org import audience, changes, grants, roles
from plane.app.serializers import ProjectListSerializer, ProjectSerializer
from plane.app.views.project.base import ProjectIdentifierEndpoint, ProjectViewSet
from plane.db.models import DEFAULT_STATES, State, Workspace

audit.register_action("project.created", "project")


class ProjectCreateView(OdAPIView, ProjectViewSet):
    """Plane's list of projects, and a new project with a grant behind each of its members."""

    access_rule = "signed_in"
    write_rule = ORG_PROJECT_CREATE

    def create(self, request, slug):
        workspace = get_object_or_404(Workspace, slug=slug)
        body = ProjectSerializer(data=request.data, context={"workspace_id": workspace.id})
        if not body.is_valid():
            # Plane's window looks for its own codes in here.
            return Response(body.errors, status=400)

        with changes.change(request.user) as ch:
            # Every project is secret, whatever the body says. Plane copies the time zone from the workspace.
            project = body.save(network=0, guest_view_all_features=True)
            State.objects.bulk_create(
                State(**state, project=project, workspace=workspace, created_by=request.user)
                for state in DEFAULT_STATES
            )
            # As in Plane, whoever is chosen to lead the project manages it too.
            for user_id in {request.user.id, project.project_lead_id} - {None}:
                only_them = audience.make([{"kind": "person", "id": user_id}])
                grants.give(ch, roles.builtin("project_manager"), only_them, {PROJECT: project.id})
            ch.audit("project.created", target_id=project.id, target_ref=project.identifier, project_id=project.id)
        return Response(ProjectListSerializer(self.get_queryset().get(id=project.id)).data, status=201)


class ProjectIdentifierView(OdAPIView, ProjectIdentifierEndpoint):
    """Whether a project has this code. Plane also says which one."""

    access_rule = "signed_in"
    http_method_names = ["get", "head", "options"]  # no page of Plane calls DELETE

    def get(self, request, slug):
        answer = super().get(request, slug=slug)
        answer.data.pop("identifiers", None)
        return answer
