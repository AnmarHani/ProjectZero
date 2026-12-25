# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path
from projectzero.org.gate.disabled import W
from projectzero.org.views.plane_members import MembersView

plane_urlpatterns = [
    plane_path(W + "members/", MembersView.as_view(actions={"get": "list"}), "workspace-member"),
    # Plane also reads one person here. No page calls it.
    plane_path(
        W + "members/<uuid:pk>/",
        MembersView.as_view(actions={"patch": "partial_update", "delete": "destroy"}),
        "workspace-member",
    ),
]
