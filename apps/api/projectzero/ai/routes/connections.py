# SPDX-License-Identifier: AGPL-3.0-only

"""API routes for multi-provider AI connections and capability routing."""

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.ai import check, config, connections, sse
from projectzero.ai.connection_models import PROVIDERS
from projectzero.ai.routes.write import StreamView
from projectzero.core.i18n import locale_of
from projectzero.core.permissions import ORG_AI_MANAGE
from projectzero.core.routing import pz_path
from projectzero.core.views import PzAPIView

MAX_EXTRA_INSTRUCTIONS = 4000


class ConnectionCreateRequest(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    provider = serializers.ChoiceField(PROVIDERS)
    base_url = serializers.CharField(max_length=500, allow_blank=True, default="")
    api_key = serializers.CharField(max_length=500, allow_blank=True, default="")
    model = serializers.CharField(max_length=200, allow_blank=True, default="")
    confirm_public = serializers.BooleanField(default=False)


class ConnectionUpdateRequest(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    provider = serializers.ChoiceField(PROVIDERS)
    base_url = serializers.CharField(max_length=500, allow_blank=True)
    api_key = serializers.CharField(max_length=500, allow_blank=True)
    clear_key = serializers.BooleanField(default=False)
    model = serializers.CharField(max_length=200, allow_blank=True)
    confirm_public = serializers.BooleanField(default=False)


class ConnectionModelsRequest(serializers.Serializer):
    provider = serializers.ChoiceField(PROVIDERS)
    base_url = serializers.CharField(max_length=500, allow_blank=True, default="")
    api_key = serializers.CharField(max_length=500, allow_blank=True, default="")
    connection_id = serializers.UUIDField(allow_null=True, default=None)


class ConnectionDraftTestRequest(ConnectionModelsRequest):
    __test__ = False

    model = serializers.CharField(max_length=200)
    first_word_seconds = serializers.IntegerField(min_value=10, max_value=600, default=None)


class SavedConnectionTestRequest(serializers.Serializer):
    __test__ = False

    first_word_seconds = serializers.IntegerField(min_value=10, max_value=600, default=None)


class TypeUpdateRequest(serializers.Serializer):
    connection_id = serializers.UUIDField(allow_null=True)
    extra_instructions = serializers.CharField(max_length=MAX_EXTRA_INSTRUCTIONS, allow_blank=True)
    allow_agentic = serializers.BooleanField()


class AssignAllRequest(serializers.Serializer):
    connection_id = serializers.UUIDField(allow_null=True)


def _checked(serializer, data, **options):
    body = serializer(data=data, **options)
    body.is_valid(raise_exception=True)
    return dict(body.validated_data)


class ConnectionsListView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def get(self, request):
        return Response({"connections": connections.list_connections(locale_of(request.user))})

    def post(self, request):
        values = _checked(ConnectionCreateRequest, request.data)
        conn = connections.create_connection(request.user, values)
        return Response(connections.serialize_connection(conn, locale_of(request.user)), status=201)


class ConnectionDetailView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def get(self, request, connection_id):
        conn = connections.get_connection(connection_id)
        return Response(connections.serialize_connection(conn, locale_of(request.user)))

    def patch(self, request, connection_id):
        conn = connections.get_connection(connection_id)
        values = _checked(ConnectionUpdateRequest, request.data, partial=True)
        conn = connections.update_connection(request.user, conn, values)
        return Response(connections.serialize_connection(conn, locale_of(request.user)))

    def delete(self, request, connection_id):
        conn = connections.get_connection(connection_id)
        force = request.query_params.get("force") in ("1", "true", "yes") or bool(
            isinstance(request.data, dict) and request.data.get("force")
        )
        return Response(connections.delete_connection(request.user, conn, force=force))


class ConnectionUsageView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def get(self, request, connection_id):
        conn = connections.get_connection(connection_id)
        return Response(connections.usage_of(conn))


class DraftConnectionModelsView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def post(self, request):
        values = _checked(ConnectionModelsRequest, request.data)
        stored = connections.get_connection(values["connection_id"]) if values["connection_id"] else None
        return Response(check.list_models_for(values["provider"], values["base_url"], values["api_key"], stored=stored))


class SavedConnectionModelsView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def post(self, request, connection_id):
        conn = connections.get_connection(connection_id)
        return Response(check.list_models_for(conn.provider, conn.base_url, "", stored=conn))


class DraftConnectionTestView(StreamView):
    access_rule = ORG_AI_MANAGE

    def post(self, request):
        values = _checked(ConnectionDraftTestRequest, request.data)
        stored = connections.get_connection(values["connection_id"]) if values["connection_id"] else None
        return sse.response(
            check.run_for_connection(
                request.user,
                provider=values["provider"],
                typed=values["base_url"],
                key=values["api_key"],
                model=values["model"].strip(),
                first_word_seconds=values["first_word_seconds"] or config.get()["first_word_seconds"],
                stored=stored,
                persist=False,
            )
        )


class SavedConnectionTestView(StreamView):
    access_rule = ORG_AI_MANAGE

    def post(self, request, connection_id):
        conn = connections.get_connection(connection_id)
        values = _checked(SavedConnectionTestRequest, request.data or {})
        return sse.response(
            check.run_for_connection(
                request.user,
                provider=conn.provider,
                typed=conn.base_url,
                key="",
                model=conn.model,
                first_word_seconds=values["first_word_seconds"] or config.get()["first_word_seconds"],
                stored=conn,
                persist=True,
            )
        )


class TypesListView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def get(self, request):
        return Response({"types": connections.list_types(locale_of(request.user))})


class TypeDetailView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def patch(self, request, capability):
        values = _checked(TypeUpdateRequest, request.data, partial=True)
        connections.update_type(request.user, capability, values)
        items = connections.list_types(locale_of(request.user))
        matched = next((item for item in items if item["capability"] == capability), None)
        return Response(matched)


class TypesAssignAllView(PzAPIView):
    access_rule = ORG_AI_MANAGE

    def post(self, request):
        values = _checked(AssignAllRequest, request.data)
        connections.assign_all_types(request.user, values["connection_id"])
        return Response({"types": connections.list_types(locale_of(request.user))})


pz_urlpatterns = [
    # Below `ai/`, because the proxy sends these addresses to the process that is never restarted.
    pz_path("ai/connections/", ConnectionsListView.as_view(), "ai-connections"),
    pz_path("ai/connections/models/", DraftConnectionModelsView.as_view(), "ai-connections-models", returns_data=False),
    pz_path("ai/connections/test/", DraftConnectionTestView.as_view(), "ai-connections-test-draft", returns_data=False),
    pz_path("ai/connections/<uuid:connection_id>/", ConnectionDetailView.as_view(), "ai-connection-detail"),
    pz_path("ai/connections/<uuid:connection_id>/usage/", ConnectionUsageView.as_view(), "ai-connection-usage"),
    pz_path(
        "ai/connections/<uuid:connection_id>/models/",
        SavedConnectionModelsView.as_view(),
        "ai-connection-models",
        returns_data=False,
    ),
    pz_path(
        "ai/connections/<uuid:connection_id>/test/",
        SavedConnectionTestView.as_view(),
        "ai-connection-test",
        returns_data=False,
    ),
    pz_path("ai/types/", TypesListView.as_view(), "ai-types"),
    pz_path("ai/types/assign-all/", TypesAssignAllView.as_view(), "ai-types-assign-all"),
    pz_path("ai/types/<str:capability>/", TypeDetailView.as_view(), "ai-type-detail"),
]
