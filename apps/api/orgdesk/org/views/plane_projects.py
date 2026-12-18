# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.org import changes, placement, projects
from orgdesk.org.models import ProjectPlace
from orgdesk.org.views.places import Place
from plane.app.serializers import ProjectListSerializer
from plane.app.views.project.base import ProjectIdentifierEndpoint, ProjectViewSet
from plane.db.models import Workspace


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
        try:
            with changes.change(request.user) as ch:
                word = f"add_{kind}" if department_id else "add_project"
                folder = placement.check_add(request.user.id, word, department_id, where["folder"])
                project = projects.create(
                    ch, workspace, request.data, kind=kind, department_id=department_id, folder=folder, where=where
                )
        except projects.NotMade as refused:
            # Plane's window looks for its own codes in here.
            return Response(refused.errors, status=400)
        return Response(ProjectListSerializer(self.get_queryset().get(id=project.id)).data, status=201)


class ProjectIdentifierView(OdAPIView, ProjectIdentifierEndpoint):
    """Whether a project has this code. Plane also says which one."""

    access_rule = "signed_in"
    http_method_names = ["get", "head", "options"]  # no page of Plane calls DELETE

    def get(self, request, slug):
        answer = super().get(request, slug=slug)
        answer.data.pop("identifiers", None)
        return answer
