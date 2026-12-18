# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.exports import ExportWorkItemsView

od_urlpatterns = [
    od_path("exports/work-items/", ExportWorkItemsView.as_view(), "exports-work-items"),
]
