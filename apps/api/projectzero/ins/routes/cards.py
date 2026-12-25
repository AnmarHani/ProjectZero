# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.ins.views_cards import CardCsvView, CardDataView, CardItemsView, CardPreviewView

pz_urlpatterns = [
    pz_path("dashboards/preview/", CardPreviewView.as_view(), "dashboard-card-preview"),
    pz_path("dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/", CardDataView.as_view(), "dashboard-card-data"),
    pz_path(
        "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/items/",
        CardItemsView.as_view(),
        "dashboard-card-items",
    ),
    pz_path(
        "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data.csv",
        CardCsvView.as_view(),
        "dashboard-card-csv",
    ),
    # The shared HTTP client normalizes every request with a trailing slash.
    pz_path(
        "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data.csv/",
        CardCsvView.as_view(),
        "dashboard-card-csv-slash",
    ),
]
