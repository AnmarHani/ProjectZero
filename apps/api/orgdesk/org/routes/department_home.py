# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.department_home import DepartmentHomeView

od_urlpatterns = [
    od_path("departments/<uuid:department_id>/home/", DepartmentHomeView.as_view(), "department-home"),
]
