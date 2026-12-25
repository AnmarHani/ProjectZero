# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.approvals import DecideView, MyApprovalsView, ResubmitView

pz_urlpatterns = [
    pz_path("me/approvals/", MyApprovalsView.as_view(), "my-approvals"),
    pz_path("approvals/<uuid:assignment_id>/decide/", DecideView.as_view(), "approval-decide"),
    pz_path("requests/<uuid:request_id>/resubmit/", ResubmitView.as_view(), "request-resubmit"),
]
