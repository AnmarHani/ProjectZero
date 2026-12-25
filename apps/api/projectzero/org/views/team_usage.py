# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org import teams
from projectzero.org.access import usage
from projectzero.org.views.teams import the_team


class TeamUsageView(PzAPIView):
    """Only managers see deletion blockers. A reader may see roles on places they can open."""

    access_rule = "custom"

    def get(self, request, team_id):
        if request.query_params.get("roles") == "1":
            team = the_team(request.user, team_id, teams.SEE)
            grants = usage.shown_to(request.user.id, usage.grants_of(team))
            return Response({"uses": grants["uses"], "hidden": {}})
        team = the_team(request.user, team_id, teams.MANAGE)
        return Response(usage.shown_to(request.user.id, usage.uses_of(team)))
