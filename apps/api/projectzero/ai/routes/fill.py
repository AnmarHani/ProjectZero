# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers

from projectzero.ai import fill, sse
from projectzero.ai.routes.write import StreamView
from projectzero.core.i18n import LOCALES
from projectzero.core.routing import pz_path

MOST_LINES = 400
LONGEST_TEXT = 2000
LONGEST_ANSWER = 5000


class _Strict(serializers.Serializer):
    def to_internal_value(self, data):
        # The texts of a form, and nothing about where they are kept.
        if isinstance(data, dict) and (unknown := set(data) - set(self.fields)):
            raise serializers.ValidationError(dict.fromkeys(unknown, "unknown"), code="unknown")
        return super().to_internal_value(data)


class FillLine(_Strict):
    context = serializers.CharField(max_length=255, required=False)
    n = serializers.IntegerField(min_value=1, max_value=9999)
    text = serializers.CharField(max_length=LONGEST_TEXT)
    about = serializers.ChoiceField(fill.ABOUT)
    to = serializers.ChoiceField(LOCALES)
    max = serializers.IntegerField(min_value=1, max_value=LONGEST_ANSWER, default=255)


class FillRequest(_Strict):
    lines = FillLine(many=True, allow_empty=False, max_length=MOST_LINES)

    def validate_lines(self, lines):
        if len({line["n"] for line in lines}) != len(lines):
            raise serializers.ValidationError("Each line needs its own number.", code="repeated")
        return lines


class FillView(StreamView):
    access_rule = "signed_in"

    def post(self, request):
        body = FillRequest(data=request.data)
        body.is_valid(raise_exception=True)
        return sse.response(fill.run(request.user, body.validated_data["lines"]))


pz_urlpatterns = [pz_path("ai/fill", FillView.as_view(), "ai-fill", returns_data=False)]
