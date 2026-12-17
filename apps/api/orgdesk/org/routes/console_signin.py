# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import plane_path
from orgdesk.org.views.console_signin import ConsoleSignInView

plane_urlpatterns = [
    plane_path("api/instances/admins/sign-in/", ConsoleSignInView.as_view(), "console-sign-in", returns_data=False)
]
