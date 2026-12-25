# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.setup import SetupCodeView, SetupGuideView, SetupView, WayBackView

pz_urlpatterns = [
    pz_path("setup/", SetupView.as_view(), "setup", returns_data=False),
    pz_path("setup/code/", SetupCodeView.as_view(), "setup-code", returns_data=False),
    pz_path("setup/guide/", SetupGuideView.as_view(), "setup-guide"),
    pz_path("setup/way-back/", WayBackView.as_view(), "setup-way-back"),
]
