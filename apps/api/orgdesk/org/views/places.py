# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.i18n import current_locale
from orgdesk.core.errors import NotFound, Refused
from orgdesk.core.permissions import DEPARTMENT, ORG_ACCESS_MANAGE, PROJECT, PROJECT_MANAGE
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, changes, placement
from orgdesk.org.access import places
from orgdesk.org.models import Department, ProjectPlace


class Place(serializers.Serializer):
    """Without a department it is that of a shared project."""

    department = serializers.UUIDField(allow_null=True, default=None)
    folder = serializers.UUIDField(allow_null=True, default=None)

    def validate(self, place):
        if place["folder"] and not place["department"]:
            raise serializers.ValidationError({"department": "The folder is in one"}, code="required")
        return place


class Move(Place):
    kind = serializers.ChoiceField(("folder", "project", "list", "type"))
    id = serializers.UUIDField()
    # Not to be left out, because without one the project would leave its department.
    department = serializers.UUIDField(allow_null=True)
    # The ID of what it is put before. Without one it comes last.
    before = serializers.UUIDField(allow_null=True, default=None)

    def validate(self, move):
        if move["kind"] == "folder" and move["folder"]:
            raise serializers.ValidationError({"folder": "A folder holds no folders"}, code="invalid")
        return super().validate(move)


class PlacesView(OdAPIView):
    """The name of every department and project, and nothing else about them. `PUT` moves something in the tree.

    The names are for the "Roles and access" page: without that of a project nobody could give it a new manager after
    its last one has left.
    """

    access_rule = ORG_ACCESS_MANAGE
    write_rule = "custom"

    def get(self, request):
        """Not those of folders and request types: an org admin is not told of them (FR-04.8)."""
        departments = Department.objects.labelled(current_locale()).values_list("id", "label")
        projects = places.projects().order_by("name").values_list("id", "name")
        rows = [(DEPARTMENT, *row) for row in departments] + [(PROJECT, *row) for row in projects]
        return Response({"results": [{"kind": kind, "id": id, "label": label} for kind, id, label in rows]})

    def put(self, request):
        body = Move(data=request.data)
        body.is_valid(raise_exception=True)
        move = body.validated_data
        with changes.change(request.user) as ch:
            placement.move(ch, move["kind"], move["id"], move["department"], move["folder"], move["before"])
        return Response(status=204)


class Kind(serializers.Serializer):
    kind = serializers.ChoiceField(ProjectPlace.Kind.choices)


class ProjectKindView(OdAPIView):
    """`PUT {kind}` turns a list into a project, or a project into a list while it has no cycle and no module."""

    # A department's queue answers as if it did not exist, whoever asks (FR-04.6). Any other project that the caller
    # may not manage is refused, also one that does not exist.
    access_rule = "custom"
    http_method_names = ["put", "options"]

    def put(self, request, project_id):
        if places.is_queue_project(project_id):
            raise NotFound()
        if not access.can(request.user.id, PROJECT_MANAGE, {PROJECT: project_id}):
            raise Refused()
        project = places.projects().get(id=project_id)
        body = Kind(data=request.data)
        body.is_valid(raise_exception=True)
        kind = body.validated_data["kind"]
        with changes.change(request.user) as ch:
            placement.change_kind(ch, project, kind)
        return Response({"kind": kind})
