# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.grants import GrantsView, GrantView

pz_urlpatterns = [
    pz_path("grants/", GrantsView.as_view(), "grants"),
    pz_path("grants/<uuid:grant_id>/", GrantView.as_view(), "grant"),
]
