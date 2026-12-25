# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.proj.workload_views import (
    WorkloadCellView,
    WorkloadChoicesView,
    WorkloadItemView,
    WorkloadMissingView,
    WorkloadView,
)

pz_urlpatterns = [
    pz_path("workload/", WorkloadView.as_view(), "workload"),
    pz_path("workload/places/", WorkloadChoicesView.as_view(), "workload-places"),
    pz_path("workload/people/<uuid:user_id>/", WorkloadCellView.as_view(), "workload-cell"),
    pz_path("workload/without-estimate/", WorkloadMissingView.as_view(what="estimate"), "workload-without-estimate"),
    pz_path("workload/without-dates/", WorkloadMissingView.as_view(what="dates"), "workload-without-dates"),
    pz_path("workload/items/<uuid:issue_id>/", WorkloadItemView.as_view(), "workload-item"),
]
