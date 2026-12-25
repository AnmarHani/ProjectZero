# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.effort import EffortOfSeveralView, EffortView

pz_urlpatterns = [
    pz_path("items/effort/read/", EffortOfSeveralView.as_view(), "items-effort"),
    pz_path("items/<uuid:issue_id>/effort/", EffortView.as_view(), "item-effort"),
]
