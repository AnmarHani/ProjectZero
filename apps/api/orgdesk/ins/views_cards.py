# SPDX-License-Identifier: AGPL-3.0-only

"""Card data and unsaved card preview endpoints (FR-20.3 to FR-20.6, FR-20.10, FR-20.11)."""

from collections.abc import Mapping

from rest_framework.response import Response

from orgdesk.core.errors import NotFound
from orgdesk.core.views import OdAPIView
from orgdesk.ins import cards, dashboards


class CardDataView(OdAPIView):
    """Compute a saved card's numbers for the signed-in viewer, applying dashboard, card and visit filters."""

    access_rule = "signed_in"

    def post(self, request, dashboard_id, card_id):
        dashboard = dashboards.get_for(request.user.id, dashboard_id)
        card = dashboard.cards.filter(id=card_id).first()
        if card is None:
            raise NotFound()
        visit_filters = request.data.get("filters") if isinstance(request.data, Mapping) else {}
        result = cards.compute(card.kind, card.spec, request.user.id, dashboard.filters, visit_filters)
        return Response(result)


class CardPreviewView(OdAPIView):
    """Compute numbers for an unsaved card spec. Nothing is stored."""

    access_rule = "signed_in"

    def post(self, request):
        data = request.data if isinstance(request.data, Mapping) else {}
        result = cards.compute(data.get("kind"), data.get("spec"), request.user.id, data.get("filters"))
        return Response(result)
