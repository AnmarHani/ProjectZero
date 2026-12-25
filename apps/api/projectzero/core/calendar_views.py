# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import calendar
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView


class HolidayName(serializers.Serializer):
    en = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    ar = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)


class Holiday(serializers.Serializer):
    on = serializers.DateField()
    name = HolidayName()


class WorkingDays(serializers.Serializer):
    week_starts = serializers.IntegerField(min_value=0, max_value=6)
    working_days = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=6), max_length=7)
    holidays = serializers.ListField(child=Holiday(), required=False, default=list)


class WorkingDaysView(PzAPIView):
    """The working days that templates and formulas count with. Everybody reads them; saving confirms them."""

    access_rule = "signed_in"
    write_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(calendar.read())

    def put(self, request):
        body = WorkingDays(data=request.data)
        body.is_valid(raise_exception=True)
        values = body.validated_data
        return Response(
            calendar.update(request.user, values["week_starts"], set(values["working_days"]), values["holidays"])
        )
