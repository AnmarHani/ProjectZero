# SPDX-License-Identifier: AGPL-3.0-only

import json
import re

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers

from projectzero.core import audit
from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.ins import dashboard_pdf, dashboards, lens, spec

NOT_IN_A_FILE_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


class Query(serializers.Serializer):
    months = serializers.JSONField(required=False)

    def validate_months(self, value):
        if (
            not isinstance(value, dict)
            or len(value) > dashboards.MOST_CARDS
            or any(
                not isinstance(month, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month)
                for month in value.values()
            )
        ):
            raise serializers.ValidationError("invalid")
        return value

    size = serializers.ChoiceField(dashboard_pdf.SIZES, default="A4")
    orientation = serializers.ChoiceField(dashboard_pdf.ORIENTATIONS, default="landscape")
    # The filters the screen shows now, as JSON. Without them, the dashboard's saved filters.
    filters = serializers.CharField(required=False, allow_blank=True, max_length=spec.LONGEST_TREE)


def _filters(given, dashboard):
    if not given:
        return dashboard.filters
    try:
        tree = json.loads(given)
    except ValueError:
        tree = None
    if spec.tree_problem(tree):
        raise Invalid("invalid", {"fields": {"filters": "invalid"}})
    if not tree:
        return dashboard.filters
    # The toolbar sends the complete tree. A direct visit-only export still applies all saved conditions.
    if dashboard.filters and tree != dashboard.filters:
        saved = _conditions(dashboard.filters)
        current = _conditions(tree)
        if current[: len(saved)] != saved:
            return {"and": saved + current}
    return tree


def _conditions(tree):
    if set(tree) == {"and"} and isinstance(tree["and"], list):
        return tree["and"]
    return [tree]


class DashboardPdfView(PzAPIView):
    """Who may view the dashboard may have it as a PDF, with their own numbers. Anyone else gets its 404."""

    access_rule = "signed_in"

    def get(self, request, dashboard_id):
        query = Query(data=request.query_params)
        if not query.is_valid():
            fields = {key: codes[0] for key, codes in serializers.ValidationError(query.errors).get_codes().items()}
            raise Invalid("invalid", {"fields": fields})
        given = query.validated_data
        user = request.user
        dashboard = dashboards.get_for(user.id, dashboard_id)
        model = dashboard_pdf.build(
            user,
            dashboard,
            size=given["size"],
            orientation=given["orientation"],
            months=given.get("months"),
            filters=_filters(given.get("filters"), dashboard),
            choice=lens.read(request.query_params),
        )
        pdf = dashboard_pdf.render(model)
        with transaction.atomic():
            audit.record(
                "dashboard.exported",
                actor=user,
                target_id=dashboard.id,
                project_id=dashboard.project_id,
                after={"size": given["size"], "orientation": given["orientation"]},
            )
        name = NOT_IN_A_FILE_NAME.sub(" ", model["title"]).strip() or "dashboard"
        day = timezone.now().astimezone(dashboard_pdf.person_zone(user)).date().isoformat()
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = content_disposition_header(True, f"{name} {day}.pdf")
        response["Cache-Control"] = "no-store"
        return response
