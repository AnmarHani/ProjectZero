# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.emergency import EmergencyAccessView
from projectzero.org.views.item_view import ItemView

pz_urlpatterns = [
    pz_path("items/<str:number>/", ItemView.as_view(), "item-view"),
    pz_path("items/<str:number>/emergency-access/", EmergencyAccessView.as_view(), "emergency-access"),
]
