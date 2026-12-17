# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import plane_path
from orgdesk.org.gate.disabled import P, W
from orgdesk.org.views.plane_activity import ItemActivityView, PersonActivityView

plane_urlpatterns = [
    plane_path(P + "issues/<uuid:issue_id>/history/", ItemActivityView.as_view(), "project-issue-history"),
    plane_path(W + "user-activity/<uuid:user_id>/", PersonActivityView.as_view(), "workspace-user-activity"),
]
