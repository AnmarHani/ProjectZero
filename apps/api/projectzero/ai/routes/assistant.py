# SPDX-License-Identifier: AGPL-3.0-only

from collections.abc import Mapping

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.ai import sse
from projectzero.ai.assistant import ask, meta, router
from projectzero.ai.assistant import run as running
from projectzero.ai.routes.write import StreamView
from projectzero.core.errors import PzError
from projectzero.core.routing import pz_path
from projectzero.core.views import PzAPIView


class Strict(serializers.Serializer):
    """Refuses a key it does not know, such as the title of what is on the screen. Only IDs have business here."""

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and (unknown := sorted(set(data) - set(self.fields))):
            raise PzError("invalid", 400, {"fields": dict.fromkeys(unknown, "unknown")})
        return super().to_internal_value(data)


class Where(Strict):
    """The page the person is on."""

    project = serializers.UUIDField(allow_null=True, default=None)
    item = serializers.UUIDField(allow_null=True, default=None)
    cycle = serializers.UUIDField(allow_null=True, default=None)
    module = serializers.UUIDField(allow_null=True, default=None)
    items = serializers.ListField(child=serializers.UUIDField(), default=list)


class Line(Strict):
    """A line of the list that the person saw last."""

    n = serializers.IntegerField(min_value=1)
    kind = serializers.CharField(max_length=20)
    id = serializers.UUIDField(allow_null=True, default=None)


def _nowhere():
    return {"project": None, "item": None, "cycle": None, "module": None, "items": []}


class AskRequest(Strict):
    text = serializers.CharField()
    mode = serializers.ChoiceField(router.KINDS, allow_null=True, default=None)
    where = Where(default=_nowhere)
    lines = Line(many=True, default=list)
    # The signed actions of the plan that is open.
    plan = serializers.ListField(child=serializers.CharField(), allow_null=True, default=None)
    write = serializers.BooleanField(default=False)


class AskView(StreamView):
    access_rule = "custom"

    def post(self, request):
        body = AskRequest(data=request.data)
        body.is_valid(raise_exception=True)
        return sse.response(ask.run(request, body.validated_data))


class MetaView(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        return Response(meta.shown(request.user))


class Step(Strict):
    """A checked action as it was signed, with what the person corrected."""

    signed = serializers.CharField()
    fields = serializers.DictField(default=dict)
    anyway = serializers.BooleanField(default=False)


class RunRequest(Strict):
    steps = Step(many=True, allow_empty=False)


class RunView(PzAPIView):
    """Runs the confirmed actions of a plan, once."""

    access_rule = "custom"

    def post(self, request):
        body = RunRequest(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(running.run(request, body.validated_data["steps"]))


class LatestRunView(PzAPIView):
    """What the newest plan did, for a panel whose connection broke while it ran."""

    access_rule = "custom"

    def get(self, request):
        return Response(running.latest(request.user))


pz_urlpatterns = [
    # Below `ai/`, because the proxy sends these addresses to the process that is never restarted.
    pz_path("ai/assistant/ask", AskView.as_view(), "assistant-ask"),
    pz_path("assistant/meta/", MetaView.as_view(), "assistant-meta"),
    pz_path("assistant/run/", RunView.as_view(), "assistant-run"),
    pz_path("assistant/runs/latest/", LatestRunView.as_view(), "assistant-runs-latest"),
]
