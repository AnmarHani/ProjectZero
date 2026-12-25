# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.ready_made import ReadyDepartmentsView

pz_urlpatterns = [
    pz_path("setup/departments/", ReadyDepartmentsView.as_view(), "setup-departments"),
]
