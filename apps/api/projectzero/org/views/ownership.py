# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Refused
from projectzero.core.permissions import ORG_ADMINS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org.access import ownership


class Transfer(serializers.Serializer):
    user_id = serializers.UUIDField()
    confirm = serializers.JSONField(write_only=True)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate_confirm(self, value):
        if value is not True:
            raise serializers.ValidationError("Confirm the transfer", code="required")
        return value


class TransferOwnerView(PzAPIView):
    access_rule = ORG_ADMINS_MANAGE

    def post(self, request):
        if getattr(request, "pz_ai_assisted", False):
            raise Refused()
        body = Transfer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        return Response(ownership.transfer(request.user, data["user_id"], data.get("reason")))
