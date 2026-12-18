# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.i18n import locale_of
from orgdesk.core.permissions import ORG_MEETINGS_MANAGE
from orgdesk.core.views import OdAPIView
from orgdesk.items.calendly import connection


class TokenRequest(serializers.Serializer):
    # What a personal access token of Calendly is made of. Anything else would only be sent to be refused.
    token = serializers.RegexField(r"^[A-Za-z0-9._~+/=-]+$", max_length=4000)


class MeetingSettingsView(OdAPIView):
    """The settings page "Meetings". It opens nothing of a Meeting."""

    access_rule = ORG_MEETINGS_MANAGE

    def get(self, request):
        return Response(connection.shown())


class CalendlyView(OdAPIView):
    access_rule = ORG_MEETINGS_MANAGE

    def put(self, request):
        body = TokenRequest(data=request.data)
        body.is_valid(raise_exception=True)
        connection.connect(request.user, body.validated_data["token"])
        return Response(connection.shown())

    def delete(self, request):
        connection.disconnect(request.user)
        return Response(status=204)


class CalendlyTestView(OdAPIView):
    access_rule = ORG_MEETINGS_MANAGE

    def post(self, request):
        return Response(connection.test(locale_of(request.user)))
