# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.ai import check, config, settings, sse
from projectzero.ai.routes.write import StreamView
from projectzero.core.i18n import locale_of
from projectzero.core.permissions import ORG_AI_MANAGE
from projectzero.core.routing import pz_path
from projectzero.core.views import PzAPIView


class SettingsRequest(serializers.Serializer):
    enabled = serializers.BooleanField()
    address = serializers.CharField(max_length=500, allow_blank=True)
    key = serializers.CharField(max_length=500, allow_blank=True)
    model = serializers.CharField(max_length=200, allow_blank=True)
    # Less than this leaves no room for an answer.
    context_tokens = serializers.IntegerField(min_value=1024, max_value=2_000_000)
    parallel = serializers.IntegerField(min_value=1, max_value=100)
    first_word_seconds = serializers.IntegerField(min_value=10, max_value=600)
    # 0 is unlimited.
    per_person_hourly = serializers.IntegerField(min_value=0, max_value=1000)
    organization_daily = serializers.IntegerField(min_value=0, max_value=100_000)
    confirm_public = serializers.BooleanField()


class ServerRequest(serializers.Serializer):
    """What is typed on the page, before it is saved."""

    address = serializers.CharField(max_length=500)
    key = serializers.CharField(max_length=500, allow_blank=True, default="")


class TestRequest(ServerRequest):
    __test__ = False  # not a test, pytest

    model = serializers.CharField(max_length=200)
    first_word_seconds = serializers.IntegerField(min_value=10, max_value=600, default=None)


def _checked(serializer, request, **options):
    body = serializer(data=request.data, **options)
    body.is_valid(raise_exception=True)
    return dict(body.validated_data)


class AiSettingsView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def get(self, request):
        return Response(settings.shown(locale_of(request.user)))

    def put(self, request):
        values = _checked(SettingsRequest, request, partial=True)
        settings.save(request.user, confirm_public=values.pop("confirm_public", False), values=values)
        return self.get(request)


class AiModelsView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def post(self, request):
        values = _checked(ServerRequest, request)
        return Response(check.list_models(values["address"].strip(), values["key"]))


class AiTestView(StreamView):
    access_rule = ORG_AI_MANAGE

    def post(self, request):
        values = _checked(TestRequest, request)
        return sse.response(
            check.run(
                request.user,
                values["address"].strip(),
                values["key"],
                values["model"],
                values["first_word_seconds"] or config.get()["first_word_seconds"],
            )
        )


pz_urlpatterns = [
    pz_path("settings/ai/", AiSettingsView.as_view(), "ai-settings"),
    pz_path("settings/ai/models/", AiModelsView.as_view(), "ai-models", returns_data=False),
    # Below `ai/`, because the proxy sends these addresses to the process that is never restarted.
    pz_path("ai/test", AiTestView.as_view(), "ai-test", returns_data=False),
]
