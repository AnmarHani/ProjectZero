# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.group_usage import GroupUsageView

od_urlpatterns = [od_path("groups/<uuid:group_id>/usage/", GroupUsageView.as_view(), "group-usage")]
