# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.permissions import DEPT_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.proj import department_rates
from projectzero.proj.budget_views import BudgetInput


class RateInput(BudgetInput):
    amount = serializers.JSONField(allow_null=True)

    def validate(self, attrs):
        return attrs if attrs["amount"] is None else super().validate(attrs)


class DepartmentRateView(PzAPIView):
    access_rule = DEPT_SETTINGS_MANAGE

    def get(self, request, department_id):
        return Response(department_rates.read(department_id))

    def put(self, request, department_id):
        body = RateInput(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(department_rates.put(department_id, **body.validated_data))
