# SPDX-License-Identifier: AGPL-3.0-only

"""A team's invite link, the requests to join it, and asking (FR-03.13 to FR-03.16). Who decides is whoever chooses the
team's members, as `teams.CHOOSE_MEMBERS` says."""

from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.errors import NotFound
from orgdesk.core.i18n import current_locale, label
from orgdesk.core.views import OdAPIView
from orgdesk.org import changes, team_joins, teams
from orgdesk.org.models import Team, TeamJoin
from orgdesk.org.views.teams import TeamRow, _rows, the_team


class Token(serializers.Serializer):
    token = serializers.CharField(max_length=128)


class JoinableTeam(TeamRow):
    asked = serializers.BooleanField(read_only=True)


def _person(join):
    if join.user:
        return {"id": str(join.user_id), "display_name": join.user.display_name, "email": join.user.email}
    return {"id": None, "display_name": join.display_name, "email": join.email}


def _join_row(join):
    return {
        "id": str(join.id),
        "person": _person(join),
        "via": join.via,
        "state": join.state,
        "asked_at": join.created_at,
    }


def _team_name(team):
    shown = label(team.name_en, team.name_ar, current_locale())
    return {"id": str(team.id), "name": {"en": team.name_en, "ar": team.name_ar, "label": shown}}


class TeamLinkView(OdAPIView):
    """`GET` says whether the team has a link that works and until when; `POST` makes a new one, which ends the old one,
    and is the only answer that holds the address; `DELETE` ends it. Both answers name the addresses that it works
    for."""

    access_rule = "custom"

    def get(self, request, team_id):
        link = team_joins.live_link(the_team(request.user, team_id, teams.CHOOSE_MEMBERS))
        live = link and {"expires_at": link.expires_at, "created_at": link.created_at}
        return Response({"link": live, "domains": sorted(team_joins.org_domains())})

    def post(self, request, team_id):
        with changes.change(request.user) as ch:
            link, url = team_joins.make_link(ch, the_team(request.user, team_id, teams.CHOOSE_MEMBERS))
        domains = sorted(team_joins.org_domains())
        return Response({"url": url, "expires_at": link.expires_at, "domains": domains}, status=201)

    def delete(self, request, team_id):
        with changes.change(request.user) as ch:
            team_joins.end_link(ch, the_team(request.user, team_id, teams.CHOOSE_MEMBERS))
        return Response(status=204)


class JoinRequestsView(OdAPIView):
    """`GET` lists the requests that wait, for whoever decides. `POST` with no body asks to join a team that allows
    it."""

    access_rule = "custom"

    def get(self, request, team_id):
        team = the_team(request.user, team_id, teams.CHOOSE_MEMBERS)
        return Response({"results": [_join_row(join) for join in team_joins.waiting(team)]})

    def post(self, request, team_id):
        # A team that does not allow asking looks the same as one that does not exist.
        team = get_object_or_404(Team.objects.filter(can_ask=True), id=team_id)
        with changes.change(request.user) as ch:
            join = team_joins.ask(ch, team, request.user)
        return Response(_join_row(join), status=201)


class JoinDecisionView(OdAPIView):
    """`POST …/approve/` or `…/decline/`."""

    access_rule = "custom"
    approves = None

    def post(self, request, team_id, join_id):
        with changes.change(request.user) as ch:
            team = the_team(request.user, team_id, teams.CHOOSE_MEMBERS)
            join = get_object_or_404(TeamJoin.objects.select_related("team", "user"), id=join_id, team=team)
            (team_joins.approve if self.approves else team_joins.decline)(ch, join)
        return Response(_join_row(join))


class JoinableTeamsView(OdAPIView):
    """The teams that allow asking and that the caller is not in, and whether they asked already."""

    access_rule = "signed_in"

    def get(self, request):
        asked = TeamJoin.objects.filter(team=OuterRef("pk"), user=request.user, state=TeamJoin.WAITING)
        rows = _rows(team_joins.joinable(request.user)).annotate(asked=Exists(asked))
        return Response({"results": JoinableTeam(rows, many=True).data})


class OwnJoinRequestsView(OdAPIView):
    """The caller's own requests that wait, with the name of each team."""

    access_rule = "self"

    def get(self, request):
        rows = [{**_join_row(join), "team": _team_name(join.team)} for join in team_joins.mine(request.user)]
        return Response({"results": rows})


class JoinByLinkView(OdAPIView):
    """`POST {token}` by a signed-in person who opened a link. Their request waits for the team's lead, and only now is
    the team named."""

    access_rule = "signed_in"

    def post(self, request):
        body = Token(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            join = team_joins.by_link(ch, body.validated_data["token"], request.user)
        request.session.pop(team_joins.SESSION_KEY, None)
        return Response({**_join_row(join), "team": _team_name(join.team)}, status=201)


class LinkStartView(OdAPIView):
    """`POST {token}` from the page behind a link, before sign-in. Answers 204 while the link works and 404 when it does
    not, and never names the team (FR-03.15). The token is kept with the session, so that a sign-in with a provider that
    leaves the page can still find it at its end."""

    access_rule = "open"

    def post(self, request):
        body = Token(data=request.data)
        body.is_valid(raise_exception=True)
        token = body.validated_data["token"]
        if not team_joins.link_of(token):
            raise NotFound()
        request.session[team_joins.SESSION_KEY] = token
        return Response(status=204)
