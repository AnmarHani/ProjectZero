# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.items import labels
from projectzero.org.access import places


class LabelName(serializers.Serializer):
    en = serializers.CharField(max_length=255, required=False, allow_blank=True)
    ar = serializers.CharField(max_length=255, required=False, allow_blank=True)


class Details(serializers.Serializer):
    name = LabelName()
    color = serializers.RegexField(r"^#(?:[a-fA-F0-9]{3}|[a-fA-F0-9]{6})$")


class SharedLabels(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        return Response(labels.report(request.user.id, places.parse(request.query_params.get("place"))))

    def post(self, request):
        body = Details(data=request.data)
        body.is_valid(raise_exception=True)
        place = places.parse(request.data.get("place"))
        return Response(labels.write(request.user, body.validated_data, place=place), status=201)


class SharedLabel(PzAPIView):
    access_rule = "custom"

    def patch(self, request, label_id):
        body = Details(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        return Response(labels.write(request.user, body.validated_data, pk=label_id))

    def delete(self, request, label_id):
        labels.remove(request.user, label_id, force=request.query_params.get("force") == "1")
        return Response(status=204)
