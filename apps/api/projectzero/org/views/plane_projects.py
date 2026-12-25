# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org import changes, placement, projects
from projectzero.org.models import ProjectPlace
from projectzero.org.views.places import Place
from plane.app.serializers import ProjectListSerializer
from plane.app.views.project.base import ProjectIdentifierEndpoint, ProjectViewSet
from plane.db.models import Workspace


class NewPlace(Place):
    status_set = serializers.UUIDField(required=False, allow_null=True)
    kind = serializers.ChoiceField(ProjectPlace.Kind.choices, default=ProjectPlace.Kind.PROJECT)


class ProjectCreateView(PzAPIView, ProjectViewSet):
    """Plane's list of projects, and a new project or list in its place, with a grant behind each of its members."""

    access_rule = "signed_in"
    write_rule = "custom"

    def create(self, request, slug):
        workspace = get_object_or_404(Workspace, slug=slug)
        where = NewPlace(data=request.data if isinstance(request.data, dict) else {})
        where.is_valid(raise_exception=True)
        where = where.validated_data
        status_set = where.pop("status_set", None)
        kind, department_id = where["kind"], where["department"]
        try:
            with changes.change(request.user) as ch:
                word = f"add_{kind}"
                folder = placement.check_add(request.user.id, word, department_id, where["folder"])
                project = projects.create(
                    ch,
                    workspace,
                    request.data,
                    kind=kind,
                    department_id=department_id,
                    folder=folder,
                    where=where,
                    status_set=status_set,
                )
        except projects.NotMade as refused:
            # Plane's window looks for its own codes in here.
            return Response(refused.errors, status=400)
        return Response(ProjectListSerializer(self.get_queryset().get(id=project.id)).data, status=201)


class ProjectIdentifierView(PzAPIView, ProjectIdentifierEndpoint):
    """Whether a project has this code. Plane also says which one."""

    access_rule = "signed_in"
    http_method_names = ["get", "head", "options"]  # no page of Plane calls DELETE

    def get(self, request, slug):
        answer = super().get(request, slug=slug)
        answer.data.pop("identifiers", None)
        return answer
