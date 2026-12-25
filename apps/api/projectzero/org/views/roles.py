# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import current_locale
from projectzero.core.permissions import CATALOGUE, KINDS, ORG_ROLES_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes, roles
from projectzero.org.models import Role
from projectzero.org.views.names import Name
from plane.utils.paginator import BasePaginator

# What an editor of roles can offer: each key with the kinds of place where it acts, from the top down.
META = {
    "permissions": [
        {
            "key": key,
            "acts_on": [kind for kind in KINDS if kind in permission.acts_on],
            "tier": permission.tier,
            "direct": permission.direct,
        }
        for key, permission in CATALOGUE.items()
    ]
}


class RoleName(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    key = serializers.CharField(read_only=True)
    name = Name()


class RoleChange(RoleName):
    permissions = serializers.ListField(child=serializers.CharField(), required=False)


class RoleEdit(RoleChange):
    reason = serializers.CharField(allow_blank=True, required=False)


class RoleRow(RoleChange):
    """The level in Plane follows from the keys."""

    tier = serializers.IntegerField(read_only=True)
    is_builtin = serializers.BooleanField(read_only=True)


def _rows():
    return Role.objects.labelled(current_locale())


def _answer(role, status=200):
    return Response(RoleRow(_rows().get(id=role.id)).data, status=status)


class RolesView(BasePaginator, PzAPIView):
    access_rule = "signed_in"
    write_rule = ORG_ROLES_MANAGE

    def get(self, request):
        rows = _rows()
        answer = self.paginate(request, queryset=rows, on_results=lambda rows: RoleRow(rows, many=True).data)
        answer.data["meta"] = META
        return answer

    def post(self, request):
        body = RoleRow(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            role = roles.create_role(ch, **body.validated_data)
        return _answer(role, status=201)


class RoleView(PzAPIView):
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
