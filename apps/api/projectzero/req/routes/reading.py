# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.reading import MyRequestsView

pz_urlpatterns = [pz_path("me/requests/", MyRequestsView.as_view(), "my-requests")]
