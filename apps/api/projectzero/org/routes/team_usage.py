# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.team_usage import TeamUsageView

pz_urlpatterns = [pz_path("teams/<uuid:team_id>/usage/", TeamUsageView.as_view(), "team-usage")]
