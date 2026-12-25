# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.auto import flow_views as views
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("automation/catalogue/", views.CatalogueView.as_view(), "automation-catalogue"),
    pz_path("automation/examples/", views.ExamplesView.as_view(), "automation-examples"),
    pz_path("automation/flows/", views.FlowsView.as_view(), "automation-flows"),
    pz_path("automation/flows/<uuid:flow_id>/", views.FlowView.as_view(), "automation-flow"),
    pz_path("automation/flows/<uuid:flow_id>/publish/", views.PublishView.as_view(), "automation-flow-publish"),
    pz_path("automation/flows/<uuid:flow_id>/state/", views.StateView.as_view(), "automation-flow-state"),
    pz_path("automation/flows/<uuid:flow_id>/versions/", views.VersionsView.as_view(), "automation-flow-versions"),
    pz_path(
        "automation/flows/<uuid:flow_id>/versions/<int:number>/restore/",
        views.RestoreView.as_view(),
        "automation-flow-restore",
    ),
    pz_path("automation/flows/<uuid:flow_id>/examples/", views.RecentItemsView.as_view(), "automation-flow-examples"),
    pz_path("automation/flows/<uuid:flow_id>/test/", views.TestView.as_view(), "automation-flow-test"),
    pz_path("automation/flows/<uuid:flow_id>/run/", views.StartView.as_view(), "automation-flow-run"),
    pz_path("automation/flows/<uuid:flow_id>/runs/", views.FlowRunsView.as_view(), "automation-flow-runs"),
    pz_path("automation/runs/<uuid:run_id>/", views.FlowRunView.as_view(), "automation-run"),
    pz_path("automation/runs/<uuid:run_id>/cancel/", views.CancelView.as_view(), "automation-run-cancel"),
    pz_path("automation/runs/<uuid:run_id>/again/", views.AgainView.as_view(), "automation-run-again"),
    pz_path("automation/hooks/<str:key>/", views.HookView.as_view(), "automation-hook", returns_data=False),
    pz_path("automation/approvals/", views.ApprovalsView.as_view(), "automation-approvals"),
    pz_path("automation/approvals/<uuid:approval_id>/", views.ApprovalView.as_view(), "automation-approval"),
]
