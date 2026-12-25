# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import LOCALES
from projectzero.core.permissions import ORG_ADMINS_MANAGE, ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import emergency_account, setup, setup_guide
from plane.authentication.rate_limit import AuthenticationThrottle
from plane.authentication.utils.login import user_login
from plane.authentication.utils.password import is_password_strong
from plane.db.models import Workspace


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=64, allow_blank=True, default="")


class NameField(serializers.CharField):
    """A name on one line."""

    def to_internal_value(self, data):
        return " ".join(super().to_internal_value(data).split())


class FoundSerializer(serializers.Serializer):
    organization = NameField(max_length=80)
    first_name = NameField(max_length=100)
    last_name = NameField(max_length=100, allow_blank=True, default="")
    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(max_length=128, trim_whitespace=False)
    language = serializers.ChoiceField(LOCALES)
    timezone = serializers.ChoiceField(Workspace.TIMEZONE_CHOICES, default="UTC")

    def validate_email(self, email):
        return email.lower()

    def validate_password(self, password):
        if not is_password_strong(password):
            raise serializers.ValidationError("Too weak", code="weak")
        return password


def _given_code(request):
    body = CodeSerializer(data=request.data)
    body.is_valid(raise_exception=True)
    return body.validated_data["code"]


class SetupView(PzAPIView):
    """Whether this server still waits for its first person, and how that person comes in."""

    access_rule = "open"

    def get_throttles(self):
        return [AuthenticationThrottle()] if self.request.method == "POST" else []

    def get(self, request):
        return Response({"needed": setup.needed()})

    def post(self, request):
        code = _given_code(request)
        # First of all, so that nobody without the code learns what else could be wrong.
        setup.check(code)
        body = FoundSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        person, workspace = setup.found(code, **body.validated_data)
        user_login(request=request, user=person, is_app=True)
        return Response({"slug": workspace.slug}, status=201)


class SetupCodeView(PzAPIView):
    """`POST {code}` before the page asks for a name and a password."""

    access_rule = "open"
    throttle_classes = [AuthenticationThrottle]

    def post(self, request):
        setup.check(_given_code(request))
        return Response(status=204)


class GuideSerializer(serializers.Serializer):
    step = serializers.CharField(required=False)
    state = serializers.ChoiceField([setup_guide.DONE, setup_guide.SKIPPED], default=setup_guide.DONE)
    hidden = serializers.BooleanField(required=False)


class SetupGuideView(PzAPIView):
    """How far the organization is set up. One progress for all who run it."""

    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(setup_guide.shown(request.user.id))

    def patch(self, request):
        body = GuideSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        setup_guide.mark(request.user.id, **body.validated_data)
        return self.get(request)


class WayBackSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=255)

    def validate_email(self, email):
        return email.lower()


class WayBackView(PzAPIView):
    """The account of the admin console. Its password and codes are in the answer that made it, and nowhere else."""

    access_rule = ORG_ADMINS_MANAGE

    def get(self, request):
        return Response({"exists": emergency_account.exists()})

    def post(self, request):
        body = WayBackSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        way = emergency_account.create(request.user, body.validated_data["email"])
        return Response(way._asdict(), status=201, headers={"Cache-Control": "no-store"})
