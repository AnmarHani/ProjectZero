# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.deactivate import DeactivateView, ReactivateView

od_urlpatterns = [
    od_path("people/<uuid:user_id>/deactivate/", DeactivateView.as_view(), "person-deactivate"),
    od_path("people/<uuid:user_id>/reactivate/", ReactivateView.as_view(), "person-reactivate"),
]
