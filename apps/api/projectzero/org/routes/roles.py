# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.roles import RolesView, RoleView

pz_urlpatterns = [
    pz_path("roles/", RolesView.as_view(), "roles"),
    pz_path("roles/<uuid:role_id>/", RoleView.as_view(), "role"),
]
