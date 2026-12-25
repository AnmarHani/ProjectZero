# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.server import ReleasesView, ServerView, UpdateView

pz_urlpatterns = [
    pz_path("settings/server/", ServerView.as_view(), "server"),
    pz_path("settings/server/releases/", ReleasesView.as_view(), "server-releases"),
    pz_path("settings/server/update/", UpdateView.as_view(), "server-update"),
]
