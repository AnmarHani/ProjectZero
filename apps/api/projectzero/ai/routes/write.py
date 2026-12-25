# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers

from projectzero.ai import sse, write
from projectzero.ai.prompts import ACTIONS
from projectzero.core.i18n import LOCALES
from projectzero.core.routing import pz_path
from projectzero.core.views import PzAPIView


class WriteRequest(serializers.Serializer):
    action = serializers.ChoiceField(ACTIONS)
    text = serializers.CharField(allow_blank=True)
    instruction = serializers.CharField(allow_blank=True, default="")
    target_language = serializers.ChoiceField(LOCALES, allow_null=True, default=None)

    def validate(self, body):
        # Anything else, such as the ID of a work item, has no business here.
        if unknown := set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError(dict.fromkeys(unknown, "unknown"), code="unknown")
        needed = {"custom": ["instruction"], "translate": ["text", "target_language"]}.get(body["action"], ["text"])
        if missing := [name for name in needed if not body[name]]:
            raise serializers.ValidationError(dict.fromkeys(missing, "required"), code="required")
        return body


class StreamView(PzAPIView):
    def perform_content_negotiation(self, request, force=False):
        """The framework knows only JSON and would refuse a browser that asks for an event stream."""
        return super().perform_content_negotiation(request, force=True)


class WriteView(StreamView):
    access_rule = "signed_in"

    def post(self, request):
        body = WriteRequest(data=request.data)
        body.is_valid(raise_exception=True)
        return sse.response(write.run(request.user, **body.validated_data))


pz_urlpatterns = [pz_path("ai/write", WriteView.as_view(), "ai-write", returns_data=False)]
