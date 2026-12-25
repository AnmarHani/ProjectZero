# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path, plane_path
from projectzero.items.views.plane_views import ProjectSavedViews, WorkspaceSavedViews
from projectzero.items.views.view_directory import ViewDirectory
from projectzero.org.gate.disabled import P, W

LIST = {"get": "list", "post": "create"}
DETAIL = {"get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy"}

plane_urlpatterns = [
    plane_path(P + "views/", ProjectSavedViews.as_view(actions=LIST.copy()), "project-view"),
    plane_path(P + "views/<uuid:pk>/", ProjectSavedViews.as_view(actions=DETAIL.copy()), "project-view"),
    plane_path(W + "views/", WorkspaceSavedViews.as_view(actions=LIST.copy()), "global-view"),
    plane_path(W + "views/<uuid:pk>/", WorkspaceSavedViews.as_view(actions=DETAIL.copy()), "global-view"),
]

pz_urlpatterns = [pz_path("views/", ViewDirectory.as_view(), "view-directory")]
