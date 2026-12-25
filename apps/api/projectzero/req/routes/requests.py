# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.requests import AskAgainView, CancelView, RequestsView, RequestView, SubmitView

pz_urlpatterns = [
    pz_path("requests/", RequestsView.as_view(), "requests"),
    pz_path("requests/<str:ref>/", RequestView.as_view(), "request"),
    pz_path("requests/<uuid:request_id>/submit/", SubmitView.as_view(), "request-submit"),
    pz_path("requests/<uuid:request_id>/cancel/", CancelView.as_view(), "request-cancel"),
    pz_path("requests/<uuid:request_id>/ask-again/", AskAgainView.as_view(), "request-ask-again"),
]
