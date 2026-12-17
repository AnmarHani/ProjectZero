# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.views.requests import CancelView, RequestsView, RequestView, SubmitView

od_urlpatterns = [
    od_path("requests/", RequestsView.as_view(), "requests"),
    od_path("requests/<uuid:request_id>/", RequestView.as_view(), "request"),
    od_path("requests/<uuid:request_id>/submit/", SubmitView.as_view(), "request-submit"),
    od_path("requests/<uuid:request_id>/cancel/", CancelView.as_view(), "request-cancel"),
]
