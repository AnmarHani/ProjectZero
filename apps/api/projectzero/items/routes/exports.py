# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.exports import ExportWorkItemsView

pz_urlpatterns = [
    pz_path("exports/work-items/", ExportWorkItemsView.as_view(), "exports-work-items"),
]
