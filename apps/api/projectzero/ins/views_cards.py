# SPDX-License-Identifier: AGPL-3.0-only

"""Card data, preview, drill-down and CSV export endpoints."""

import json
import re
from collections.abc import Mapping

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound
from projectzero.core.views import PzAPIView
from projectzero.ins import cache as card_cache
from projectzero.ins import cards, dashboards, drill, lens, spec
from projectzero.ins import csv as card_csv

NOT_IN_A_FILE_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


class _Group(serializers.Serializer):
    key = serializers.CharField(allow_null=True, required=False, default=None, max_length=255)
    empty = serializers.BooleanField(required=False, default=False)


class _ItemsBody(serializers.Serializer):
    filters = serializers.DictField(required=False, allow_null=True, default=dict)
    group = _Group(allow_null=True, required=False, default=None)
    cursor = serializers.IntegerField(min_value=0, max_value=10**9, required=False, allow_null=True, default=0)
    per_page = serializers.IntegerField(min_value=1, max_value=100, required=False, default=50)


class _CsvQuery(serializers.Serializer):
    filters = serializers.CharField(required=False, allow_blank=True, max_length=spec.LONGEST_TREE)


def _get_card(user_id, dashboard_id, card_id):
    dashboard = dashboards.get_for(user_id, dashboard_id)
    card = dashboard.cards.filter(id=card_id).first()
    if card is None:
        raise NotFound()
    return dashboard, card


def _parse_visit_filters(raw):
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        parsed = None
    if spec.tree_problem(parsed):
        raise Invalid("invalid", {"fields": {"filters": "invalid"}})
    return parsed


class CardDataView(PzAPIView):
    """Compute a saved card's numbers for the signed-in viewer, applying dashboard, card and visit filters."""

    access_rule = "signed_in"

    def post(self, request, dashboard_id, card_id):
        dashboard, card = _get_card(request.user.id, dashboard_id, card_id)
        visit_filters = request.data.get("filters") if isinstance(request.data, Mapping) else {}
        result = card_cache.saved(
            request.user,
            dashboard,
            card,
            visit_filters,
            month=request.query_params.get("month"),
            refresh=isinstance(request.data, Mapping) and request.data.get("refresh") is True,
            choice=lens.read(request.query_params),
        )
        return Response(result)


class CardItemsView(PzAPIView):
    """List the exact scoped rows behind a saved card or one clicked group of it."""

    access_rule = "signed_in"

    def post(self, request, dashboard_id, card_id):
        dashboard, card = _get_card(request.user.id, dashboard_id, card_id)
        page = {name: request.query_params[name] for name in ("cursor", "per_page") if request.query_params.get(name)}
        body = _ItemsBody(data=page | (request.data if isinstance(request.data, Mapping) else {}))
        body.is_valid(raise_exception=True)
        data = body.validated_data
        result = drill.list_items(
            card.kind,
            card.spec,
            request.user.id,
            dashboard.filters,
            data["filters"] or {},
            group=data["group"],
            cursor=data["cursor"] or 0,
            per_page=data["per_page"],
            choice=lens.read(request.query_params),
        )
        return Response(result)


class CardCsvView(PzAPIView):
    """Download a saved card's computed data as UTF-8 CSV with BOM, or `409` if the card has an error."""

    access_rule = "signed_in"

    def get(self, request, dashboard_id, card_id):
        query = _CsvQuery(data=request.query_params)
        if not query.is_valid():
            fields = {key: codes[0] for key, codes in serializers.ValidationError(query.errors).get_codes().items()}
            raise Invalid("invalid", {"fields": fields})
        dashboard, card = _get_card(request.user.id, dashboard_id, card_id)
        visit_filters = _parse_visit_filters(query.validated_data.get("filters"))
        result = cards.compute(
            card.kind,
            card.spec,
            request.user.id,
            dashboard.filters,
            visit_filters,
            month=request.query_params.get("month"),
            choice=lens.read(request.query_params),
        )
        payload = card_csv.render(result, i18n.locale_of(request.user))
        name = NOT_IN_A_FILE_NAME.sub(" ", card.title).strip() or "card"
        response = HttpResponse(payload, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = content_disposition_header(True, f"{name}.csv")
        response["Cache-Control"] = "no-store"
        return response


class CardPreviewView(PzAPIView):
    """Compute numbers for an unsaved card spec. Nothing is stored."""

    access_rule = "signed_in"

    def post(self, request):
        data = request.data if isinstance(request.data, Mapping) else {}
        result = cards.compute(
            data.get("kind"),
            data.get("spec"),
            request.user.id,
            data.get("filters"),
            month=request.query_params.get("month"),
            choice=lens.read(request.query_params),
        )
        return Response(result)
