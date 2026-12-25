# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.department_home import DepartmentHomeView

pz_urlpatterns = [
    pz_path("departments/<uuid:department_id>/home/", DepartmentHomeView.as_view(), "department-home"),
]
