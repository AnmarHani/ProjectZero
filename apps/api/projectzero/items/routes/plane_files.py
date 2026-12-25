# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path
from projectzero.items.views.plane_files import ItemFilesView

plane_urlpatterns = [
    plane_path(
        "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/",
        ItemFilesView.as_view(),
        "project-issue-attachments",
    ),
]
