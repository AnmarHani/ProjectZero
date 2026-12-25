# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from projectzero.core.routing import plane_path
from projectzero.items.views.plane_states import ProjectStates, WorkspaceStates
from projectzero.org.gate.disabled import P, W

BASE = P + "states/"
ONE = BASE + "<uuid:pk>/"

plane_urlpatterns = [
    plane_path(W + "states/", WorkspaceStates.as_view(), "workspace-state"),
    plane_path(BASE, ProjectStates.as_view(actions={"get": "list", "post": "create"}), "project-states"),
    plane_path(
        ONE,
        ProjectStates.as_view(actions={"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        "project-state",
    ),
    plane_path(ONE + "mark-default/", ProjectStates.as_view(actions={"post": "mark_as_default"}), "project-state"),
]
