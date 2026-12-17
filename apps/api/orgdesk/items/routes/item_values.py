# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.item_values import ItemValuesView, ReadValuesView

od_urlpatterns = [
    od_path("items/values/read/", ReadValuesView.as_view(), "item-values-read"),
    od_path("items/<uuid:issue_id>/values/", ItemValuesView.as_view(), "item-values", ai_assisted=True),
]
