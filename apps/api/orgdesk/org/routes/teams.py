# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.team_joins import (
    JoinableTeamsView,
    JoinByLinkView,
    JoinDecisionView,
    JoinRequestsView,
    LinkStartView,
    OwnJoinRequestsView,
    TeamLinkView,
)
from orgdesk.org.views.teams import OwnTeamsView, TeamMembersView, TeamsView, TeamView

od_urlpatterns = [
    od_path("teams/", TeamsView.as_view(), "teams"),
    od_path("teams/<uuid:team_id>/", TeamView.as_view(), "team"),
    od_path("teams/<uuid:team_id>/members/", TeamMembersView.as_view(), "team-members"),
    od_path("me/teams/", OwnTeamsView.as_view(), "my-teams"),
    # Joining a team (FR-03.13 to FR-03.16). `joinable/` stands before the address with the ID, which it is not.
    od_path("teams/joinable/", JoinableTeamsView.as_view(), "teams-joinable"),
    od_path("teams/<uuid:team_id>/link/", TeamLinkView.as_view(), "team-link"),
    od_path("teams/<uuid:team_id>/join-requests/", JoinRequestsView.as_view(), "team-join-requests"),
    od_path(
        "teams/<uuid:team_id>/join-requests/<uuid:join_id>/approve/",
        JoinDecisionView.as_view(approves=True),
        "team-join-approve",
    ),
    od_path(
        "teams/<uuid:team_id>/join-requests/<uuid:join_id>/decline/",
        JoinDecisionView.as_view(approves=False),
        "team-join-decline",
    ),
    od_path("me/join-requests/", OwnJoinRequestsView.as_view(), "my-join-requests"),
    od_path("join/", JoinByLinkView.as_view(), "team-join-by-link"),
    od_path("join/start/", LinkStartView.as_view(), "team-join-start"),
]
