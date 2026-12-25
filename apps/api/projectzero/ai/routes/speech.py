# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from projectzero.ai import speech
from projectzero.core.errors import PzError
from projectzero.core.permissions import ORG_AI_MANAGE
from projectzero.core.routing import pz_path
from projectzero.core.views import PzAPIView


class SpeechSettingsRequest(serializers.Serializer):
    address = serializers.CharField(max_length=500, allow_blank=True)
    model = serializers.CharField(max_length=200, allow_blank=True, default="")
    # Left out, the stored one stays, as long as the address does.
    key = serializers.CharField(max_length=500, allow_blank=True, default="")
    confirm_public = serializers.BooleanField(default=False)


class SpeechSettingsView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def get(self, request):
        return Response(speech.shown())

    def put(self, request):
        body = SpeechSettingsRequest(data=request.data)
        body.is_valid(raise_exception=True)
        speech.save(request.user, **body.validated_data)
        return self.get(request)


class SpeechRequest(serializers.Serializer):
    audio = serializers.FileField()
    language = serializers.ChoiceField(["en", "ar"])


class SpeechThrottle(UserRateThrottle):
    scope = "pz_speech"
    rate = "120/hour"


class SpeechView(PzAPIView):
    """The words of a recording. Only the person who spoke gets them."""

    access_rule = "self"
    parser_classes = [MultiPartParser]
    throttle_classes = [SpeechThrottle]

    def throttled(self, request, wait):
        raise PzError("too_many", 429, message_key="ai.speech_too_many")

    def post(self, request):
        body = SpeechRequest(data=request.data)
        body.is_valid(raise_exception=True)
        audio = body.validated_data["audio"]
        if audio.size > speech.MAX_BYTES:
            raise PzError("recording_too_long", 413, message_key="ai.recording_too_long")
        return Response({"text": speech.text_of(audio.read(), body.validated_data["language"])})


pz_urlpatterns = [
    pz_path("settings/ai/speech/", SpeechSettingsView.as_view(), "ai-speech-settings"),
    pz_path("ai/speech/", SpeechView.as_view(), "ai-speech"),
]
