# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path
from projectzero.org.gate.disabled import P, W
from projectzero.org.views.plane_last_visited import LastVisitedView
from projectzero.org.views.plane_project_members import ProjectMembersView
from projectzero.org.views.plane_projects import ProjectCreateView, ProjectIdentifierView

plane_urlpatterns = [
    plane_path(W + "projects/", ProjectCreateView.as_view(actions={"get": "list", "post": "create"}), "project"),
    plane_path(W + "project-identifiers/", ProjectIdentifierView.as_view(), "project-identifiers"),
    plane_path("api/users/last-visited-workspace/", LastVisitedView.as_view(), "workspace-project-details"),
    plane_path(P + "members/", ProjectMembersView.as_view(actions={"get": "list", "post": "create"}), "project-member"),
    plane_path(
        P + "members/<uuid:pk>/",
        ProjectMembersView.as_view(actions={"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        "project-member",
    ),
]
