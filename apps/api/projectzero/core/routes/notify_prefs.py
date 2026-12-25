# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.notify_views import NotificationPreferencesView
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("me/notification-preferences/", NotificationPreferencesView.as_view(), "notification-preferences")
]
