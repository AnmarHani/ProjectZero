# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from projectzero.core import support
from projectzero.core.errors import PzError
from projectzero.core.views import PzAPIView
from plane.utils.host import base_host


class Message(serializers.Serializer):
    text = serializers.CharField(max_length=5000)
    # Where the person was, without the server, so that the email leads to no other site.
    page = serializers.RegexField(r"^/(?!/)[^\\\s]*\Z", max_length=500, required=False)
    picture = serializers.FileField(required=False)


class SupportThrottle(UserRateThrottle):
    scope = "pz_support"
    rate = "10/hour"


class SupportView(PzAPIView):
    """What a person writes to the support address of the organization."""

    access_rule = "self"
    parser_classes = [MultiPartParser]
    throttle_classes = [SupportThrottle]

    def throttled(self, request, wait):
        raise PzError("too_many", 429, message_key="support.too_many")

    def post(self, request):
        body = Message(data=request.data)
        body.is_valid(raise_exception=True)
        given = body.validated_data
        page = given.get("page")
        url = f"{base_host(request, is_app=True)}{page}" if page else None
        support.send(request.user, given["text"], url, given.get("picture"))
        return Response(status=204)
