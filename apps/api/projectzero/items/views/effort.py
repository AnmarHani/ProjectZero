# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.items import effort


class Estimate(serializers.Serializer):
    minutes = serializers.IntegerField(min_value=1, max_value=effort.MOST_MINUTES, allow_null=True)


class Several(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), max_length=effort.MOST_READ)


class EffortView(PzAPIView):
    access_rule = "custom"

    def put(self, request, issue_id):
        body = Estimate(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(effort.change(request.user, issue_id, body.validated_data["minutes"]))


class EffortOfSeveralView(PzAPIView):
    """For the rows of a list. A read: the IDs may be too many for an address."""

    access_rule = "custom"

    def post(self, request):
        body = Several(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(effort.read(request.user.id, body.validated_data["ids"]))
