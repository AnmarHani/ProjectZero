# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.ins.views_cards import CardCsvView, CardDataView, CardItemsView, CardPreviewView

od_urlpatterns = [
    od_path("dashboards/preview/", CardPreviewView.as_view(), "dashboard-card-preview"),
    od_path("dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/", CardDataView.as_view(), "dashboard-card-data"),
    od_path(
        "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/items/",
        CardItemsView.as_view(),
        "dashboard-card-items",
    ),
    od_path(
        "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data.csv",
        CardCsvView.as_view(),
        "dashboard-card-csv",
    ),
]
