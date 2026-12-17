# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.roles import RolesView, RoleView

od_urlpatterns = [
    od_path("roles/", RolesView.as_view(), "roles"),
    od_path("roles/<uuid:role_id>/", RoleView.as_view(), "role"),
]
