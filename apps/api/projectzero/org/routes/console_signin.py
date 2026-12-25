# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path
from projectzero.org.views.console_signin import ConsoleSignInView

plane_urlpatterns = [
    plane_path("api/instances/admins/sign-in/", ConsoleSignInView.as_view(), "console-sign-in", returns_data=False)
]
