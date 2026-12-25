# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.personal import MovePersonalTaskView, PersonalTasksView, PersonalTaskView

pz_urlpatterns = [
    pz_path("me/personal-tasks/", PersonalTasksView.as_view(), "personal-tasks"),
    pz_path("me/personal-tasks/<uuid:task_id>/", PersonalTaskView.as_view(), "personal-task"),
    pz_path("me/personal-tasks/<uuid:task_id>/move/", MovePersonalTaskView.as_view(), "personal-task-move"),
]
