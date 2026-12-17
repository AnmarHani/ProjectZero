# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.views.types import PublishView, RequestTypesView, RequestTypeView, RetireView

od_urlpatterns = [
    od_path("departments/<uuid:department_id>/request-types/", RequestTypesView.as_view(), "request-types"),
    od_path("request-types/<uuid:type_id>/", RequestTypeView.as_view(), "request-type"),
    od_path("request-types/<uuid:type_id>/publish/", PublishView.as_view(), "request-type-publish"),
    od_path("request-types/<uuid:type_id>/retire/", RetireView.as_view(), "request-type-retire"),
]
