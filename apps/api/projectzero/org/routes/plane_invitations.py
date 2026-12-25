# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path
from projectzero.org.gate.disabled import W
from projectzero.org.views.plane_invitations import InvitationsView

plane_urlpatterns = [
    plane_path(
        W + "invitations/",
        InvitationsView.as_view(actions={"get": "list", "post": "create"}),
        "workspace-invitations",
    ),
    # Plane changes the role of an invitation here. Ours has none: invite the address again to change anything.
    plane_path(
        W + "invitations/<uuid:pk>/",
        InvitationsView.as_view(actions={"delete": "destroy"}),
        "workspace-invitations",
    ),
]
