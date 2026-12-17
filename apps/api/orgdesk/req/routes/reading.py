# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.views.reading import MyRequestsView

od_urlpatterns = [od_path("me/requests/", MyRequestsView.as_view(), "my-requests")]
