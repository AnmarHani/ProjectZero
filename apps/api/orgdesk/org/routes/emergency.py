# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.emergency import EmergencyAccessView
from orgdesk.org.views.item_view import ItemView

od_urlpatterns = [
    od_path("items/<str:number>/", ItemView.as_view(), "item-view"),
    od_path("items/<str:number>/emergency-access/", EmergencyAccessView.as_view(), "emergency-access"),
]
