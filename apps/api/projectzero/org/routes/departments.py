# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.departments import (
    DepartmentMembersView,
    DepartmentsView,
    DepartmentView,
    DepartmentWorkingDaysView,
)

pz_urlpatterns = [
    pz_path("departments/", DepartmentsView.as_view(), "departments"),
    pz_path("departments/<uuid:department_id>/", DepartmentView.as_view(), "department"),
    pz_path("departments/<uuid:department_id>/members/", DepartmentMembersView.as_view(), "department-members"),
    pz_path(
        "departments/<uuid:department_id>/working-days/",
        DepartmentWorkingDaysView.as_view(),
        "department-working-days",
    ),
]
