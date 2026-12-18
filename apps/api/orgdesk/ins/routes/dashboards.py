# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.ins.views_dashboard_pdf import DashboardPdfView
from orgdesk.ins.views_dashboards import CardsView, CardView, DashboardsView, DashboardView

od_urlpatterns = [
    od_path("dashboards/", DashboardsView.as_view(), "dashboards"),
    od_path("dashboards/<uuid:dashboard_id>/", DashboardView.as_view(), "dashboard"),
    od_path("dashboards/<uuid:dashboard_id>/cards/", CardsView.as_view(), "dashboard-cards"),
    od_path("dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/", CardView.as_view(), "dashboard-card"),
    od_path("dashboards/<uuid:dashboard_id>/pdf/", DashboardPdfView.as_view(), "dashboard-pdf"),
]
