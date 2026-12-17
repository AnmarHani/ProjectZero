# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.views.portal import PortalTypesView, PortalTypeView

od_urlpatterns = [
    od_path("portal/types/", PortalTypesView.as_view(), "portal-types"),
    od_path("portal/types/<uuid:type_id>/", PortalTypeView.as_view(), "portal-type"),
]
