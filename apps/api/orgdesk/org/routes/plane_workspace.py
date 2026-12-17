# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import plane_path
from orgdesk.org.gate.disabled import W
from orgdesk.org.views.plane_workspace import WorkspaceFileView, WorkspaceSavedView, WorkspaceView

FILES = "api/assets/v2/workspaces/<str:slug>/"

plane_urlpatterns = [
    # There is no way to delete the workspace.
    plane_path(W, WorkspaceView.as_view(actions={"get": "retrieve", "patch": "partial_update"}), "workspace"),
    plane_path(
        W + "views/<uuid:pk>/",
        WorkspaceSavedView.as_view(actions={"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        "global-view",
    ),
    plane_path(
        FILES,
        WorkspaceFileView.as_view(http_method_names=["post"]),
        "workspace-file-assets",
        returns_data=False,
    ),
    plane_path(
        FILES + "<uuid:asset_id>/",
        WorkspaceFileView.as_view(http_method_names=["get", "head", "patch", "delete"]),
        "workspace-file-assets",
    ),
]
