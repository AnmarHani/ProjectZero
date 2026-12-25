# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.audit.views import AuditActionsView, AuditExportView, AuditView
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("audit/", AuditView.as_view(), "audit"),
    pz_path("audit/actions/", AuditActionsView.as_view(), "audit-actions"),
    pz_path("audit/export/", AuditExportView.as_view(), "audit-export"),
]
