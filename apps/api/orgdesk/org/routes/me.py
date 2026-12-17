# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.me import MeView

od_urlpatterns = [od_path("me/", MeView.as_view(), "me")]
