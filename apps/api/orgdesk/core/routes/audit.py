# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.audit.views import AuditActionsView, AuditExportView, AuditView
from orgdesk.core.routing import od_path

od_urlpatterns = [
    od_path("audit/", AuditView.as_view(), "audit"),
    od_path("audit/actions/", AuditActionsView.as_view(), "audit-actions"),
    od_path("audit/export/", AuditExportView.as_view(), "audit-export"),
]
