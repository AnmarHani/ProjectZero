# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.i18n import current_locale
from orgdesk.core.permissions import CATALOGUE, DEPARTMENT, ORG_ROLES_MANAGE, ORGANIZATION, PROJECT
from orgdesk.core.views import OdAPIView
from orgdesk.org import changes, roles
from orgdesk.org.models import Role
from orgdesk.org.views.names import Name
from plane.utils.paginator import BasePaginator

# What an editor of roles can offer.
META = {"permissions": [{"key": key, **permission._asdict()} for key, permission in CATALOGUE.items()]}


class RoleName(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    key = serializers.CharField(read_only=True)
    name = Name()


class RoleChange(RoleName):
    permissions = serializers.ListField(child=serializers.CharField(), required=False)
    tier = serializers.ChoiceField((5, 15, 20), allow_null=True, required=False)


class RoleEdit(RoleChange):
    reason = serializers.CharField(allow_blank=True, required=False)


class RoleRow(RoleChange):
    place_type = serializers.ChoiceField((ORGANIZATION, DEPARTMENT, PROJECT))
    is_builtin = serializers.BooleanField(read_only=True)


def _rows():
    return Role.objects.labelled(current_locale())


def _answer(role, status=200):
    return Response(RoleRow(_rows().get(id=role.id)).data, status=status)


class RolesView(BasePaginator, OdAPIView):
    access_rule = "signed_in"
    write_rule = ORG_ROLES_MANAGE

    def get(self, request):
        rows = _rows()
        if place_type := request.query_params.get("place_type"):
            rows = rows.filter(place_type=place_type)
        answer = self.paginate(request, queryset=rows, on_results=lambda rows: RoleRow(rows, many=True).data)
        answer.data["meta"] = META
        return answer

    def post(self, request):
        body = RoleRow(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            role = roles.create_role(ch, **body.validated_data)
        return _answer(role, status=201)


class RoleView(OdAPIView):
    access_rule = ORG_ROLES_MANAGE

    def patch(self, request, role_id):
        """What is left out stays as it is."""
        body = RoleEdit(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.pop("reason", None)) as ch:
            role = get_object_or_404(Role, id=role_id)
            roles.update_role(ch, role, **wanted)
        return _answer(role)
