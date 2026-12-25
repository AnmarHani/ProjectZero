# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.req.views.department_requests import DepartmentRequestsView

pz_urlpatterns = [
    pz_path("departments/<uuid:department_id>/requests/", DepartmentRequestsView.as_view(), "department-requests")
]
