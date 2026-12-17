# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.teams import OwnTeamsView, TeamMembersView, TeamsView, TeamView

od_urlpatterns = [
    od_path("teams/", TeamsView.as_view(), "teams"),
    od_path("teams/<uuid:team_id>/", TeamView.as_view(), "team"),
    od_path("teams/<uuid:team_id>/members/", TeamMembersView.as_view(), "team-members"),
    od_path("me/teams/", OwnTeamsView.as_view(), "my-teams"),
]
