# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.grants import GrantsView, GrantView

od_urlpatterns = [
    od_path("grants/", GrantsView.as_view(), "grants"),
    od_path("grants/<uuid:grant_id>/", GrantView.as_view(), "grant"),
]
