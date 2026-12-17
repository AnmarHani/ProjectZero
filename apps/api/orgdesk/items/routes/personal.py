# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.personal import MovePersonalTaskView, PersonalTasksView, PersonalTaskView

od_urlpatterns = [
    od_path("me/personal-tasks/", PersonalTasksView.as_view(), "personal-tasks"),
    od_path("me/personal-tasks/<uuid:task_id>/", PersonalTaskView.as_view(), "personal-task"),
    od_path("me/personal-tasks/<uuid:task_id>/move/", MovePersonalTaskView.as_view(), "personal-task-move"),
]
