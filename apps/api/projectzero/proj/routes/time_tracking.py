# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.proj.time_views import (
    ItemTimerView,
    ItemTimeView,
    TimeEntryView,
    TimeLockView,
    TimerControlView,
    TimerView,
    WeekView,
)

pz_urlpatterns = [
    pz_path("items/<uuid:issue_id>/time/", ItemTimeView.as_view(), "item-time"),
    pz_path("items/<uuid:issue_id>/time/timer/", ItemTimerView.as_view(), "item-time-timer"),
    pz_path("time/timer/", TimerView.as_view(), "time-timer"),
    pz_path("time/timer/pause/", TimerControlView.as_view(action="pause"), "time-timer-pause"),
    pz_path("time/timer/resume/", TimerControlView.as_view(action="resume"), "time-timer-resume"),
    pz_path("time/timer/stop/", TimerControlView.as_view(action="stop"), "time-timer-stop"),
    pz_path("time/entries/<uuid:entry_id>/", TimeEntryView.as_view(), "time-entry"),
    pz_path("time/week/", WeekView.as_view(), "time-week"),
    pz_path("projects/<uuid:project_id>/time/lock/", TimeLockView.as_view(), "time-lock"),
]
