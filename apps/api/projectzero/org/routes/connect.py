# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path, pz_path
from projectzero.org.connect.finding import OF_RESOURCE, OF_SERVER, RESOURCE
from projectzero.org.views.connect import ConnectView, EndView, FindingView, GiveView, RegisterView

# A program asks for these under the root of the server, and the first one also with the path that it was given.
plane_urlpatterns = [
    plane_path(path.removeprefix("/"), FindingView.as_view(), "connect-finding", returns_data=False)
    for path in (OF_RESOURCE, OF_RESOURCE + RESOURCE, OF_RESOURCE + RESOURCE + "/", OF_SERVER)
]
pz_urlpatterns = [
    pz_path("connect/", ConnectView.as_view(), "connect", returns_data=False),
    pz_path("connect/token/", GiveView.as_view(), "connect-token", returns_data=False),
    pz_path("connect/register/", RegisterView.as_view(), "connect-register", returns_data=False),
    pz_path("connect/revoke/", EndView.as_view(), "connect-revoke", returns_data=False),
]
