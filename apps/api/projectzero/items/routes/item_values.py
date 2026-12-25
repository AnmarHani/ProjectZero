# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.item_values import ItemValuesView, ReadValuesView

pz_urlpatterns = [
    pz_path("items/values/read/", ReadValuesView.as_view(), "item-values-read"),
    pz_path("items/<uuid:issue_id>/values/", ItemValuesView.as_view(), "item-values", ai_assisted=True),
]
