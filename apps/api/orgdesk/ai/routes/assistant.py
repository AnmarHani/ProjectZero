# SPDX-License-Identifier: AGPL-3.0-only

from collections.abc import Mapping

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.ai import sse
from orgdesk.ai.assistant import ask, meta, router
from orgdesk.ai.assistant import run as running
from orgdesk.ai.routes.write import StreamView
from orgdesk.core.errors import OdError
from orgdesk.core.routing import od_path
from orgdesk.core.views import OdAPIView


class Strict(serializers.Serializer):
    """Refuses a key it does not know, such as the title of what is on the screen. Only IDs have business here."""

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and (unknown := sorted(set(data) - set(self.fields))):
            raise OdError("invalid", 400, {"fields": dict.fromkeys(unknown, "unknown")})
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


class MetaView(OdAPIView):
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


class RunView(OdAPIView):
    """Runs the confirmed actions of a plan, once (FR-34.15)."""

    access_rule = "custom"

    def post(self, request):
        body = RunRequest(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(running.run(request, body.validated_data["steps"]))


class LatestRunView(OdAPIView):
    """What the newest plan did, for a panel whose connection broke while it ran (FR-34.43)."""

    access_rule = "custom"

    def get(self, request):
        return Response(running.latest(request.user))


od_urlpatterns = [
    # Below `ai/`, because the proxy sends these addresses to the process that is never restarted.
    od_path("ai/assistant/ask", AskView.as_view(), "assistant-ask"),
    od_path("assistant/meta/", MetaView.as_view(), "assistant-meta"),
    od_path("assistant/run/", RunView.as_view(), "assistant-run"),
    od_path("assistant/runs/latest/", LatestRunView.as_view(), "assistant-runs-latest"),
]
