# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.auto import connection_views as views
from projectzero.core.routing import pz_path

_ONE = "automation/connections/<uuid:connection_id>/"

pz_urlpatterns = [
    pz_path("automation/connections/", views.ConnectionsView.as_view(), "automation-connections"),
    pz_path(_ONE, views.ConnectionView.as_view(), "automation-connection"),
    pz_path(f"{_ONE}check/", views.CheckView.as_view(), "automation-connection-check"),
    pz_path(f"{_ONE}sign-in/", views.SignInView.as_view(), "automation-connection-sign-in"),
    pz_path(
        "automation/connections/callback/<str:kind>/",
        views.CallbackView.as_view(),
        "automation-connection-callback",
        returns_data=False,
    ),
    pz_path("settings/automation/apps/", views.AppsView.as_view(), "automation-apps"),
]
