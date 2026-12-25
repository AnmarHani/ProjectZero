# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.permissions import DEPT_STRUCTURE_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes
from projectzero.org.models import Department
from projectzero.req import statuses
from projectzero.req.service.lifecycle import WORKING


class Name(serializers.Serializer):
    en = serializers.CharField(max_length=100, allow_blank=True)
    ar = serializers.CharField(max_length=100, allow_blank=True)


class One(serializers.Serializer):
    id = serializers.UUIDField(allow_null=True)
    standard = serializers.ChoiceField(WORKING)
    name = Name()


class Everything(serializers.Serializer):
    statuses = One(many=True)
    # The deleted ones, and which status their requests get.
    move = serializers.DictField(child=serializers.UUIDField(), default=dict)


class RequestStatusesView(PzAPIView):
    access_rule = DEPT_STRUCTURE_MANAGE

    def get(self, request, department_id):
        return self._answer(get_object_or_404(Department, id=department_id))

    def put(self, request, department_id):
        body = Everything(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user) as ch:
            department = get_object_or_404(Department, id=department_id)
            moves = {serializers.UUIDField().run_validation(old): new for old, new in wanted["move"].items()}
            statuses.save(ch, department, wanted["statuses"], moves)
        return self._answer(department)

    def _answer(self, department):
        locale = i18n.current_locale()
        rows = [
            {
                "id": row.id,
                "standard": row.standard,
                "is_system": row.is_system,
                "name": i18n.name(row.name_en, row.name_ar, locale),
            }
            for row in statuses.of(department.id)
        ]
        return Response({"results": rows})
