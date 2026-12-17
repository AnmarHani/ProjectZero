# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import i18n
from orgdesk.core.i18n import locale_of
from orgdesk.core.mail import settings
from orgdesk.core.permissions import ORG_EMAIL_MANAGE
from orgdesk.core.views import OdAPIView

# More than a person reads. "Retry all" takes the others too.
MOST = 100


class SettingsSerializer(serializers.Serializer):
    # A name or an address, without a port or "smtp://".
    host = serializers.RegexField(r"^[\w.:-]+\Z", max_length=255, allow_blank=True)
    port = serializers.IntegerField(min_value=1, max_value=65535)
    security = serializers.ChoiceField(["tls", "ssl", "none"])
    username = serializers.CharField(max_length=255, allow_blank=True)
    password = serializers.CharField(max_length=500, allow_blank=True, default="", trim_whitespace=False)
    from_address = serializers.EmailField(max_length=255, allow_blank=True)

    def validate(self, values):
        if values["host"] and not values["from_address"]:
            raise serializers.ValidationError({"from_address": "Every email needs a sender"}, code="required")
        return values


class TestSerializer(serializers.Serializer):
    __test__ = False  # not a test, pytest

    to = serializers.EmailField(max_length=255)


class EmailSettingsView(OdAPIView):
    access_rule = ORG_EMAIL_MANAGE

    def get(self, request):
        return Response(settings.shown(locale_of(request.user)))

    def put(self, request):
        body = SettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        settings.save(request.user, **body.validated_data)
        return self.get(request)


class EmailTestView(OdAPIView):
    access_rule = ORG_EMAIL_MANAGE

    def post(self, request):
        body = TestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(settings.test(body.validated_data["to"], locale_of(request.user)))


class EmailFailuresView(OdAPIView):
    access_rule = ORG_EMAIL_MANAGE

    def get(self, request):
        locale, found = locale_of(request.user), settings.failures()
        emails = list(found[:MOST])
        again = settings.next_attempts(emails)
        rows = [
            {
                "id": email.id,
                "recipient": "" if email.private else email.recipient,
                "kind": "reminder" if email.private else email.kind,
                "created_at": email.created_at,
                "attempts": email.attempts,
                "reason": i18n.t(f"mail.{email.last_error_plain}", locale),
                "next_attempt_at": again.get(str(email.id)),
            }
            for email in emails
        ]
        return Response({"results": rows, "total": found.count()})


class EmailRetryView(OdAPIView):
    """One failed email, or all of them."""

    access_rule = ORG_EMAIL_MANAGE

    def post(self, request, email_id=None):
        emails = [get_object_or_404(settings.failures(), id=email_id)] if email_id else settings.failures()
        return Response({"queued": settings.retry(emails)})
