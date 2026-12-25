# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from projectzero.core.routing import plane_path
from projectzero.items.views.plane_labels import ProjectLabels
from projectzero.org.gate.disabled import P

LABELS = P + "issue-labels/"

plane_urlpatterns = [
    plane_path(LABELS, ProjectLabels.as_view(actions={"get": "list", "post": "create"}), "project-issue-labels"),
    plane_path(
        LABELS + "<uuid:pk>/",
        ProjectLabels.as_view(actions={"patch": "partial_update", "delete": "destroy"}),
        "project-issue-labels",
    ),
]
