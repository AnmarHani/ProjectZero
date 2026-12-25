# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import DEPT_REQUESTS_ASSIGN, PROJECT, PROJECT_ITEMS_WRITE
from projectzero.core.views import PzAPIView
from projectzero.items import team_work
from projectzero.org import access


class Location(serializers.Serializer):
    project = serializers.UUIDField(required=False)
    type = serializers.UUIDField(required=False)


class TeamOptionsView(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        params = Location(data=request.query_params)
        params.is_valid(raise_exception=True)
        place = params.validated_data
        if len(place) != 1:
            raise Invalid()
        permission = PROJECT_ITEMS_WRITE if PROJECT in place else DEPT_REQUESTS_ASSIGN
        if not access.permissions(request.user.id, place):
            raise NotFound()
        if not access.can(request.user.id, permission, place):
            raise Refused()
        rows = team_work.eligible(place).select_related("department")
        return Response(
            [
                {
                    "id": team.id,
                    "label": team.label,
                    "department": team.department_id
                    and {
                        "id": team.department_id,
                        "label": i18n.label(team.department.name_en, team.department.name_ar, i18n.current_locale()),
                    },
                }
                for team in rows
            ]
        )


class Assignment(serializers.Serializer):
    team = serializers.UUIDField(allow_null=True)


class TeamView(PzAPIView):
    access_rule = "custom"

    def get(self, request, issue_id):
        return Response(team_work.answer(request.user, team_work.task(request.user, issue_id)))

    @transaction.atomic
    def put(self, request, issue_id):
        item = team_work.task(request.user, issue_id, writing=True)
        body = Assignment(data=request.data)
        body.is_valid(raise_exception=True)
        team_work.set_team(request.user, item, body.validated_data["team"], {PROJECT: item.project_id})
        return Response(team_work.answer(request.user, item))


class TeamCommandView(PzAPIView):
    access_rule = "custom"
    command = None

    @transaction.atomic
    def post(self, request, issue_id):
        item = team_work.task(request.user, issue_id, writing=True)
        team_work.assign(request.user, item, self.command)
        return Response(team_work.answer(request.user, item))


class MyTeamWorkView(PzAPIView):
    access_rule = "self"

    def get(self, request):
        return Response({"teams": team_work.mine(request.user)})
