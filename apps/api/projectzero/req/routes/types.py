# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.types import CopyView, PublishView, RequestTypesView, RequestTypeView, RetireView

pz_urlpatterns = [
    pz_path("departments/<uuid:department_id>/request-types/", RequestTypesView.as_view(), "request-types"),
    pz_path("request-types/<uuid:type_id>/", RequestTypeView.as_view(), "request-type"),
    pz_path("request-types/<uuid:type_id>/publish/", PublishView.as_view(), "request-type-publish"),
    pz_path("request-types/<uuid:type_id>/retire/", RetireView.as_view(), "request-type-retire"),
    pz_path("request-types/<uuid:type_id>/copy/", CopyView.as_view(), "request-type-copy"),
]
