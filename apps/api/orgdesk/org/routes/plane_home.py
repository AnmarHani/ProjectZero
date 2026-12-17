# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import plane_path
from orgdesk.org.gate.disabled import W
from orgdesk.org.views.plane_home import HomePreferencesView

plane_urlpatterns = [
    plane_path(W + "home-preferences/", HomePreferencesView.as_view(), "workspace-home-preference"),
]
