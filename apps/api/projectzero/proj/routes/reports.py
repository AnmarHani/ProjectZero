# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.proj import report_views as views

PROJECT, REPORT, OVERVIEW = "projects/<uuid:project_id>/", "reports/<uuid:report_id>/", "projects/overview/"
pz_urlpatterns = [
    pz_path(PROJECT + "reports/", views.ProjectReportsView.as_view(), "project-reports"),
    pz_path(PROJECT + "reports/widgets/", views.ReportWidgetsView.as_view(), "project-report-widgets"),
    pz_path(PROJECT + "reports/preview/", views.ReportPreviewView.as_view(), "project-report-preview"),
    pz_path(PROJECT + "health/", views.ProjectHealthView.as_view(), "project-health"),
    pz_path(REPORT, views.ReportView.as_view(), "report"),
    pz_path(REPORT + "again/", views.ReportAgainView.as_view(), "report-again"),
    pz_path(REPORT + "file/", views.ReportFileView.as_view(), "report-file"),
    pz_path(OVERVIEW, views.OverviewPageView.as_view(), "projects-overview"),
    pz_path(OVERVIEW + "export/", views.OverviewExportView.as_view(), "projects-overview-export"),
    pz_path(OVERVIEW + "views/", views.OverviewViewsView.as_view(), "projects-overview-views"),
    pz_path(OVERVIEW + "views/<uuid:view_id>/", views.OverviewViewView.as_view(), "projects-overview-view"),
]
