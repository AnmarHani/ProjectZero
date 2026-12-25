# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.portal import PortalDepartmentsView, PortalTypesView, PortalTypeView

pz_urlpatterns = [
    pz_path("portal/types/", PortalTypesView.as_view(), "portal-types"),
    pz_path("portal/departments/", PortalDepartmentsView.as_view(), "portal-departments"),
    pz_path("portal/types/<uuid:type_id>/", PortalTypeView.as_view(), "portal-type"),
]
