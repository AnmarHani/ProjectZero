# SPDX-License-Identifier: AGPL-3.0-only

from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Conflict, PzError
from projectzero.core.i18n import locale_of
from projectzero.core.permissions import ORG_MEETINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.items import meeting_upkeep
from projectzero.items.calendly import connection, event_types

# The button "Read now" is refused this soon after a reading.
READ_AGAIN_AFTER = timedelta(minutes=1)


class TokenRequest(serializers.Serializer):
    # What a personal access token of Calendly is made of. Anything else would only be sent to be refused.
    token = serializers.RegexField(r"^[A-Za-z0-9._~+/=-]+$", max_length=4000)


class MeetingSettingsView(PzAPIView):
    """The settings page "Meetings". It opens nothing of a Meeting."""

    access_rule = ORG_MEETINGS_MANAGE

    def get(self, request):
        return Response(connection.shown())


class CalendlyView(PzAPIView):
    access_rule = ORG_MEETINGS_MANAGE

    def put(self, request):
        body = TokenRequest(data=request.data)
        body.is_valid(raise_exception=True)
        connection.connect(request.user, body.validated_data["token"])
        return Response(connection.shown())

    def delete(self, request):
        connection.disconnect(request.user)
        return Response(status=204)


class CalendlyTestView(PzAPIView):
    access_rule = ORG_MEETINGS_MANAGE

    def post(self, request):
        return Response(connection.test(locale_of(request.user)))


class EventTypesView(PzAPIView):
    access_rule = ORG_MEETINGS_MANAGE

    def get(self, request):
        return Response(event_types.listed(request.user))


class LinkRequest(serializers.Serializer):
    event_type = serializers.CharField(max_length=300)
    # None removes the link.
    project = serializers.UUIDField(allow_null=True)


class LinkView(PzAPIView):
    access_rule = ORG_MEETINGS_MANAGE

    def put(self, request):
        body = LinkRequest(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        return Response(event_types.link(request.user, data["event_type"], data["project"]))


class ReadNowView(PzAPIView):
    """Queues the job that reads Calendly. A job that already waits is the one that runs."""

    access_rule = ORG_MEETINGS_MANAGE

    def post(self, request):
        if not connection.is_connected():
            raise Conflict("calendly_not_connected", message_key="calendly.not_connected")
        last = connection.status().get("last_try_at")
        if last and timezone.now() - datetime.fromisoformat(last) < READ_AGAIN_AFTER:
            raise PzError("too_soon", 429, message_key="calendly.too_soon")
        meeting_upkeep.queue()
        return Response(status=202)
