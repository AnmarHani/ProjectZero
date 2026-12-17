# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.core.views_worktabs import WorkTabsView

od_urlpatterns = [od_path("me/work-tabs/", WorkTabsView.as_view(), "work-tabs")]
