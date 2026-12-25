# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.meeting_notes import ItemMeetingNotesView, MeetingFollowUpView, MeetingNotesView
from projectzero.items.views.meetings import (
    EndedMeetingsView,
    EndedMeetingView,
    ItemMeetingView,
    MeetingsMetaView,
    ReadMeetingsView,
)

pz_urlpatterns = [
    pz_path("meetings/meta/", MeetingsMetaView.as_view(), "meetings-meta"),
    pz_path("meetings/read/", ReadMeetingsView.as_view(), "meetings-read"),
    pz_path("items/<uuid:issue_id>/meeting/", ItemMeetingView.as_view(), "item-meeting"),
    pz_path("meetings/ended/", EndedMeetingsView.as_view(), "meetings-ended"),
    pz_path("meetings/ended/<uuid:issue_id>/", EndedMeetingView.as_view(), "meeting-ended"),
    pz_path("meetings/<uuid:meeting_id>/notes/", MeetingNotesView.as_view(), "meeting-notes"),
    pz_path("items/<uuid:issue_id>/meeting/notes/", ItemMeetingNotesView.as_view(), "item-meeting-notes"),
    pz_path(
        "meetings/<uuid:meeting_id>/notes/actions/<uuid:action_id>/task/",
        MeetingFollowUpView.as_view(),
        "meeting-follow-up",
    ),
]
