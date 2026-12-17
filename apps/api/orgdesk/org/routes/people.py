# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.people import PersonView

od_urlpatterns = [od_path("people/<uuid:user_id>/", PersonView.as_view(), "person")]
