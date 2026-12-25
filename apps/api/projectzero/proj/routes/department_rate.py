# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.proj.department_rate_views import DepartmentRateView

pz_urlpatterns = [pz_path("departments/<uuid:department_id>/rate/", DepartmentRateView.as_view(), "department-rate")]
