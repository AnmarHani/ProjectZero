# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.views.approvals import DecideView, MyApprovalsView, ResubmitView

od_urlpatterns = [
    od_path("me/approvals/", MyApprovalsView.as_view(), "my-approvals"),
    od_path("approvals/<uuid:assignment_id>/decide/", DecideView.as_view(), "approval-decide"),
    od_path("requests/<uuid:request_id>/resubmit/", ResubmitView.as_view(), "request-resubmit"),
]
