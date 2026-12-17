# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.notify_views import NotificationPreferencesView
from orgdesk.core.routing import od_path

od_urlpatterns = [
    od_path("me/notification-preferences/", NotificationPreferencesView.as_view(), "notification-preferences")
]
