# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.team_usage import TeamUsageView

od_urlpatterns = [od_path("teams/<uuid:team_id>/usage/", TeamUsageView.as_view(), "team-usage")]
