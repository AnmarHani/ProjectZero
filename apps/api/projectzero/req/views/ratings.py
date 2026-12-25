# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import NotFound
from projectzero.core.views import PzAPIView
from projectzero.req import detail
from projectzero.req.models import Request
from projectzero.req.service import ratings


class Answer(serializers.Serializer):
    score = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(allow_blank=True, required=False, max_length=1000)


class RatingView(PzAPIView):
    access_rule = "custom"

    def post(self, request, request_id):
        if not Request.objects.visible_to(request.user.id, include_emergency=False).filter(pk=request_id).exists():
            raise NotFound()
        body = Answer(data=request.data)
        body.is_valid(raise_exception=True)
        saved = ratings.rate(request.user, request_id, **body.validated_data)
        return Response(detail.detail(saved, request.user.id))
