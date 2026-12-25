# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.items.views.task_types import ItemTaskTypeView, TaskTypesView, TaskTypeView

PROJECT = "projects/<uuid:project_id>/"
pz_urlpatterns = [
    pz_path(PROJECT + "task-types/", TaskTypesView.as_view(), "task-types"),
    pz_path(PROJECT + "task-types/<uuid:task_type_id>/", TaskTypeView.as_view(), "task-type"),
    pz_path(PROJECT + "items/<uuid:issue_id>/task-type/", ItemTaskTypeView.as_view(), "item-task-type"),
]
