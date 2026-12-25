# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.items.views.calendar import AppointmentView, CalendarShareView, CalendarView, MeetingPeopleView

pz_urlpatterns = [
    pz_path("meetings/calendar/", CalendarView.as_view(), "meeting-calendar"),
    pz_path("meetings/calendar/<uuid:meeting_id>/", AppointmentView.as_view(), "meeting-calendar-entry"),
    pz_path("meetings/shares/<uuid:viewer_id>/", CalendarShareView.as_view(), "meeting-calendar-share"),
    pz_path("meetings/people/", MeetingPeopleView.as_view(), "meeting-people"),
]
