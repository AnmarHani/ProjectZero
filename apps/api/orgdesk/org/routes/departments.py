# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.departments import DepartmentMembersView, DepartmentsView, DepartmentView

od_urlpatterns = [
    od_path("departments/", DepartmentsView.as_view(), "departments"),
    od_path("departments/<uuid:department_id>/", DepartmentView.as_view(), "department"),
    od_path("departments/<uuid:department_id>/members/", DepartmentMembersView.as_view(), "department-members"),
]
