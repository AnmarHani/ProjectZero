# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.notify_views import MarkAllReadView, NotificationListView, UnreadCountView
from projectzero.core.routing import plane_path

plane_urlpatterns = [
    plane_path(
        "api/workspaces/<str:slug>/users/notifications/",
        NotificationListView.as_view({"get": "list"}),
        "notifications",
    ),
    plane_path(
        "api/workspaces/<str:slug>/users/notifications/unread/",
        UnreadCountView.as_view(),
        "unread-notifications",
    ),
    plane_path(
        "api/workspaces/<str:slug>/users/notifications/mark-all-read/",
        MarkAllReadView.as_view({"post": "create"}),
        "mark-all-read-notifications",
    ),
]
