# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import current_locale
from projectzero.core.errors import NotFound, Refused
from projectzero.core.permissions import DEPARTMENT, ORG_ACCESS_MANAGE, PROJECT, PROJECT_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import access, changes, placement
from projectzero.org.access import places
from projectzero.org.models import Department, ProjectPlace


class Place(serializers.Serializer):
    """Without a department it is that of a shared project."""

    department = serializers.UUIDField(allow_null=True, default=None)
    folder = serializers.UUIDField(allow_null=True, default=None)


class Move(Place):
    kind = serializers.ChoiceField(("folder", "project", "list", "type"))
    id = serializers.UUIDField()
    # Not to be left out, because without one the project would leave its department.
    department = serializers.UUIDField(allow_null=True)
    status_map = serializers.DictField(child=serializers.DictField(child=serializers.UUIDField()), required=False)
    token = serializers.CharField(required=False, max_length=128)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    # The ID of what it is put before. Without one it comes last.
    before = serializers.UUIDField(allow_null=True, default=None)

    def validate(self, move):
        if move["kind"] == "folder" and move["folder"]:
            raise serializers.ValidationError({"folder": "A folder holds no folders"}, code="invalid")
        return super().validate(move)


class PlacesView(PzAPIView):
    """The name of every department and project, and nothing else about them. `PUT` moves something in the tree.

    The names are for the "Roles and access" page: without that of a project nobody could give it a new manager after
    its last one has left.
    """

    access_rule = ORG_ACCESS_MANAGE
    write_rule = "custom"

    def get(self, request):
        """Not those of folders and request types: an org admin is not told of them."""
        departments = Department.objects.labelled(current_locale()).values_list("id", "label")
        projects = places.projects().order_by("name").values_list("id", "name")
        rows = [(DEPARTMENT, *row) for row in departments] + [(PROJECT, *row) for row in projects]
        return Response({"results": [{"kind": kind, "id": id, "label": label} for kind, id, label in rows]})

    def put(self, request):
        body = Move(data=request.data)
        body.is_valid(raise_exception=True)
        move = body.validated_data
        with changes.change(request.user, move.pop("reason", None)) as ch:
            placement.move(ch, **move)
        return Response(status=204)


class Kind(serializers.Serializer):
    kind = serializers.ChoiceField(ProjectPlace.Kind.choices)


class ProjectKindView(PzAPIView):
    """`PUT {kind}` turns a list into a project, or a project into a list while it has no cycle and no module."""

    # A department's queue answers as if it did not exist, whoever asks. Any other project that the caller
    # may not manage is refused, also one that does not exist.
    access_rule = "custom"
    http_method_names = ["put", "options"]

    def put(self, request, project_id):
        with changes.change(request.user) as ch:
            if places.is_queue_project(project_id):
                raise NotFound()
            if not access.can(request.user.id, PROJECT_MANAGE, {PROJECT: project_id}):
                raise Refused()
            project = places.projects().filter(id=project_id).first()
            if project is None:
                raise Refused()
            body = Kind(data=request.data)
            body.is_valid(raise_exception=True)
            kind = body.validated_data["kind"]
            placement.change_kind(ch, project, kind)
        return Response({"kind": kind})
