# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.meetings import (
    EndedMeetingsView,
    EndedMeetingView,
    ItemMeetingView,
    MeetingsMetaView,
    ReadMeetingsView,
)

od_urlpatterns = [
    od_path("meetings/meta/", MeetingsMetaView.as_view(), "meetings-meta"),
    od_path("meetings/read/", ReadMeetingsView.as_view(), "meetings-read"),
    od_path("items/<uuid:issue_id>/meeting/", ItemMeetingView.as_view(), "item-meeting"),
    od_path("meetings/ended/", EndedMeetingsView.as_view(), "meetings-ended"),
    od_path("meetings/ended/<uuid:issue_id>/", EndedMeetingView.as_view(), "meeting-ended"),
]
