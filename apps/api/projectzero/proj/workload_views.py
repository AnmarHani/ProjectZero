# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.proj import workload


class _Asked(serializers.Serializer):
    by = serializers.ChoiceField(list(workload.SHOWN), default="day")
    period = serializers.IntegerField(min_value=0, max_value=1000, default=0)
    page = serializers.IntegerField(min_value=0, max_value=10_000, default=0)


class _Plan(serializers.Serializer):
    assignee_ids = serializers.ListField(child=serializers.UUIDField(), max_length=100)
    start_date = serializers.DateField(allow_null=True)
    target_date = serializers.DateField(allow_null=True)

    def validate(self, plan):
        if plan["start_date"] and plan["target_date"] and plan["start_date"] > plan["target_date"]:
            raise serializers.ValidationError({"start_date": "after_due_date"}, code="after_due_date")
        return plan


class _Move(_Plan):
    previous = _Plan()


def _checked(serializer):
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class WorkloadView(PzAPIView):
    """Everybody sees themselves, and whoever answers for people sees those too."""

    access_rule = "custom"

    def get(self, request):
        params = request.query_params
        asked = _checked(_Asked(data=params))
        chosen = workload.place_of(params.get("place"))
        return Response(workload.read(request.user, asked["by"], asked["period"], chosen, asked["page"]))


class WorkloadChoicesView(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        return Response(workload.choices(request.user))


class WorkloadCellView(PzAPIView):
    access_rule = "custom"

    def get(self, request, user_id):
        params = request.query_params
        first, last = workload.day_of(params.get("from")), workload.day_of(params.get("to"))
        return Response(workload.cell(request.user, user_id, first, last, workload.place_of(params.get("place"))))


class WorkloadMissingView(PzAPIView):
    access_rule = "custom"
    what = None

    def get(self, request):
        params = request.query_params
        page = _checked(_Asked(data=params))["page"]
        return Response(workload.missing(request.user, self.what, workload.place_of(params.get("place")), page))


class WorkloadItemView(PzAPIView):
    access_rule = "custom"

    def put(self, request, issue_id):
        wanted = _checked(_Move(data=request.data))
        previous = wanted.pop("previous")
        return Response(workload.change(request.user, issue_id, dict(wanted), dict(previous)))
