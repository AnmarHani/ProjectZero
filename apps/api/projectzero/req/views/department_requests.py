# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.views import PzAPIView
from projectzero.req import department_requests
from projectzero.req.views.reading import Page


class Query(Page):
    filter = serializers.ChoiceField(department_requests.FILTERS, default="all")
    type = serializers.UUIDField(required=False)
    team = serializers.UUIDField(required=False)


class DepartmentRequestsView(PzAPIView):
    access_rule = "custom"

    def get(self, request, department_id):
        user_id = request.user.id
        found = department_requests.scope(user_id, department_id)
        query = Query(data={key: value for key, value in request.query_params.items() if value != ""})
        query.is_valid(raise_exception=True)
        locale = i18n.current_locale()
        answer = department_requests.page(found, user_id, locale, **query.validated_data)
        # The columns of a board, only beside requests that the person may see: a board without them shows none.
        columns = department_requests.statuses(department_id, locale) if answer["counts"]["all"] else []
        return Response(answer | {"statuses": columns})
