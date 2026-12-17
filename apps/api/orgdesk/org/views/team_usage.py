# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.org import teams
from orgdesk.org.access import usage
from orgdesk.org.views.teams import the_team


class TeamUsageView(OdAPIView):
    """Where the team is used, for those who may delete it."""

    access_rule = "custom"

    def get(self, request, team_id):
        team = the_team(request.user, team_id, teams.MANAGE)
        return Response(usage.shown_to(request.user.id, usage.uses_of(team)))
