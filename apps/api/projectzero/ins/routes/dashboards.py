# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.ins.views_dashboard_pdf import DashboardPdfView
from projectzero.ins.views_dashboards import (
    CardsView,
    CardView,
    DashboardCopyView,
    DashboardPinView,
    DashboardsView,
    DashboardView,
)
from projectzero.ins.views_draft import DashboardDraftView

pz_urlpatterns = [
    pz_path("dashboards/", DashboardsView.as_view(), "dashboards"),
    pz_path("dashboards/ai-draft/", DashboardDraftView.as_view(), "dashboard-ai-draft"),
    pz_path("dashboards/<uuid:dashboard_id>/", DashboardView.as_view(), "dashboard"),
    pz_path("dashboards/<uuid:dashboard_id>/copy/", DashboardCopyView.as_view(), "dashboard-copy"),
    pz_path("dashboards/<uuid:dashboard_id>/pin/", DashboardPinView.as_view(), "dashboard-pin"),
    pz_path("dashboards/<uuid:dashboard_id>/cards/", CardsView.as_view(), "dashboard-cards"),
    pz_path("dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/", CardView.as_view(), "dashboard-card"),
    pz_path("dashboards/<uuid:dashboard_id>/pdf/", DashboardPdfView.as_view(), "dashboard-pdf"),
]
