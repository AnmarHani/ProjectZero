# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.team_joins import (
    JoinableTeamsView,
    JoinByLinkView,
    JoinDecisionView,
    JoinRequestsView,
    LinkStartView,
    OwnJoinRequestsView,
    TeamLinkView,
)
from projectzero.org.views.teams import OwnTeamsView, TeamMembersView, TeamsView, TeamView

pz_urlpatterns = [
    pz_path("teams/", TeamsView.as_view(), "teams"),
    pz_path("teams/<uuid:team_id>/", TeamView.as_view(), "team"),
    pz_path("teams/<uuid:team_id>/members/", TeamMembersView.as_view(), "team-members"),
    pz_path("me/teams/", OwnTeamsView.as_view(), "my-teams"),
    # Joining a team. `joinable/` stands before the address with the ID, which it is not.
    pz_path("teams/joinable/", JoinableTeamsView.as_view(), "teams-joinable"),
    pz_path("teams/<uuid:team_id>/link/", TeamLinkView.as_view(), "team-link"),
    pz_path("teams/<uuid:team_id>/join-requests/", JoinRequestsView.as_view(), "team-join-requests"),
    pz_path(
        "teams/<uuid:team_id>/join-requests/<uuid:join_id>/approve/",
        JoinDecisionView.as_view(approves=True),
        "team-join-approve",
    ),
    pz_path(
        "teams/<uuid:team_id>/join-requests/<uuid:join_id>/decline/",
        JoinDecisionView.as_view(approves=False),
        "team-join-decline",
    ),
    pz_path("me/join-requests/", OwnJoinRequestsView.as_view(), "my-join-requests"),
    pz_path("join/", JoinByLinkView.as_view(), "team-join-by-link"),
    pz_path("join/start/", LinkStartView.as_view(), "team-join-start"),
]
