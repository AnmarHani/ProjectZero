# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.statuses import RequestStatusesView

pz_urlpatterns = [
    pz_path("departments/<uuid:department_id>/request-statuses/", RequestStatusesView.as_view(), "request-statuses"),
]
