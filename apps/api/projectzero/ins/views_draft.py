# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.ai import config
from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.views import PzAPIView
from projectzero.ins import dashboards, draft


class DraftRequest(serializers.Serializer):
    prompt = serializers.CharField(max_length=2000)
    mode = serializers.ChoiceField(choices=tuple(draft.LIMITS))
    dashboard_id = serializers.UUIDField(required=False)
    scope = serializers.DictField(child=serializers.UUIDField(), required=False)

    def validate_scope(self, scope):
        if set(scope) not in ({"project_id"}, {"department_id"}):
            raise serializers.ValidationError("Invalid scope")
        return scope


def _settings():
    settings = config.for_capability("dashboards")
    if not settings["enabled"]:
        raise NotFound()
    return settings


class DashboardDraftView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        _settings()
        return Response({"enabled": True})

    def post(self, request):
        settings = _settings()
        body = DraftRequest(data=request.data)
        body.is_valid(raise_exception=True)
        if not isinstance(request.data["prompt"], str):
            raise Invalid()
        values = body.validated_data
        if dashboard_id := values.pop("dashboard_id", None):
            # get_for can materialize a ready-made dashboard. Drafting must never create one.
            dashboard = dashboards.visible_to(request.user.id).filter(id=dashboard_id).first()
            if dashboard is None:
                raise NotFound()
            if not dashboards.can_edit(request.user.id, dashboard):
                raise Refused("view_only", message_key="dashboards.view_only")
        return Response(draft.generate(request.user.id, i18n.locale_of(request.user), settings, **values))
