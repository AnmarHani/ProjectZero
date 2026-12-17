# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.i18n import current_locale
from orgdesk.core.permissions import ORG_GROUPS_MANAGE
from orgdesk.core.views import OdAPIView
from orgdesk.org import changes, groups
from orgdesk.org.models import Group
from orgdesk.org.views.members import MEMBER_COUNT, MembersView
from orgdesk.org.views.names import Name
from plane.utils.paginator import BasePaginator


class GroupName(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = Name()


class GroupRow(GroupName):
    member_count = serializers.IntegerField(read_only=True)


def _rows():
    return Group.objects.labelled(current_locale()).annotate(member_count=MEMBER_COUNT)


def _answer(group, status=200):
    return Response(GroupRow(_rows().get(id=group.id)).data, status=status)


class GroupsView(BasePaginator, OdAPIView):
    access_rule = ORG_GROUPS_MANAGE

    def get(self, request):
        return self.paginate(request, queryset=_rows(), on_results=lambda rows: GroupRow(rows, many=True).data)

    def post(self, request):
        body = GroupRow(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            group = groups.create(ch, **body.validated_data)
        return _answer(group, status=201)


class GroupView(OdAPIView):
    access_rule = ORG_GROUPS_MANAGE

    def patch(self, request, group_id):
        body = GroupRow(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            group = get_object_or_404(Group, id=group_id)
            groups.rename(ch, group, **body.validated_data)
        return _answer(group)

    def delete(self, request, group_id):
        with changes.change(request.user) as ch:
            groups.delete(ch, get_object_or_404(Group, id=group_id))
        return Response(status=204)


class GroupMembersView(MembersView):
    access_rule = ORG_GROUPS_MANAGE
    model = Group
    service = groups
