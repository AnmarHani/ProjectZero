# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.proj.time_views import (
    ItemTimerView,
    ItemTimeView,
    TimeEntryView,
    TimeLockView,
    TimerStopView,
    TimerView,
    WeekView,
)

od_urlpatterns = [
    od_path("items/<uuid:issue_id>/time/", ItemTimeView.as_view(), "item-time"),
    od_path("items/<uuid:issue_id>/time/timer/", ItemTimerView.as_view(), "item-time-timer"),
    od_path("time/timer/", TimerView.as_view(), "time-timer"),
    od_path("time/timer/stop/", TimerStopView.as_view(), "time-timer-stop"),
    od_path("time/entries/<uuid:entry_id>/", TimeEntryView.as_view(), "time-entry"),
    od_path("time/week/", WeekView.as_view(), "time-week"),
    od_path("projects/<uuid:project_id>/time/lock/", TimeLockView.as_view(), "time-lock"),
]
