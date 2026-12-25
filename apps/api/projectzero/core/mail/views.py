# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import email_rules, i18n
from projectzero.core.i18n import locale_of
from projectzero.core.mail import settings
from projectzero.core.permissions import ORG_EMAIL_MANAGE
from projectzero.core.views import PzAPIView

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


class EmailSettingsView(PzAPIView):
    access_rule = ORG_EMAIL_MANAGE

    def get(self, request):
        return Response(settings.shown(locale_of(request.user)))

    def put(self, request):
        body = SettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        settings.save(request.user, **body.validated_data)
        return self.get(request)


class RuleSerializer(serializers.Serializer):
    kind = serializers.CharField()
    state = serializers.ChoiceField(email_rules.State.values)


class RulesSerializer(serializers.Serializer):
    results = RuleSerializer(many=True)


class EmailKindsView(PzAPIView):
    """Every kind of notice that can go by email, by group. The state is None where nobody can change it."""

    access_rule = ORG_EMAIL_MANAGE

    def get(self, request):
        locale, states = locale_of(request.user), email_rules.states()
        return Response(
            {
                "groups": [
                    {
                        "key": group,
                        "label": i18n.t(f"email_kinds.group.{group}", locale),
                        "kinds": [
                            {"kind": kind, "label": email_rules.label(kind, locale), "state": states.get(kind)}
                            for kind in kinds
                        ],
                    }
                    for group, kinds in email_rules.kinds().items()
                ]
            }
        )

    def put(self, request):
        body = RulesSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        email_rules.save(request.user, {row["kind"]: row["state"] for row in body.validated_data["results"]})
        return self.get(request)


class EmailTestView(PzAPIView):
    access_rule = ORG_EMAIL_MANAGE

    def post(self, request):
        body = TestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(settings.test(body.validated_data["to"], locale_of(request.user)))


class EmailFailuresView(PzAPIView):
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


class EmailRetryView(PzAPIView):
    """One failed email, or all of them."""

    access_rule = ORG_EMAIL_MANAGE

    def post(self, request, email_id=None):
        emails = [get_object_or_404(settings.failures(), id=email_id)] if email_id else settings.failures()
        return Response({"queued": settings.retry(emails)})
