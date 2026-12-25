# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Case, Count, Exists, OuterRef, Prefetch, When
from django.db.models.functions import Coalesce, Lower
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from projectzero.core.errors import Refused
from projectzero.core.i18n import current_locale
from projectzero.core.views import PzAPIView
from projectzero.org import changes, people, team_joins, teams
from projectzero.org.models import Department, Team, TeamMember
from projectzero.org.views.departments import DepartmentName
from projectzero.org.views.members import MEMBER_COUNT, MembersView
from projectzero.org.views.names import Name
from plane.utils.paginator import BasePaginator


class TeamName(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = Name()


class TeamRow(TeamName):
    # None for a team of the organization.
    department = DepartmentName(read_only=True)
    member_count = serializers.IntegerField(read_only=True)
    # Whether a signed-in person may ask to join it.
    can_ask = serializers.BooleanField(read_only=True)
    waiting = serializers.IntegerField(read_only=True)

    def to_representation(self, instance):
        row = super().to_representation(instance)
        if row.get("waiting") is None:
            row.pop("waiting", None)
        return row


class Person(serializers.Serializer):
    id = serializers.UUIDField(source="user_id")
    display_name = serializers.CharField(source="user.display_name")


class TeamWithLeads(TeamRow):
    # Who leads it, for the list of teams. Who may ask to join learns only its name and size.
    leads = Person(many=True, source="lead_rows")


class OwnTeam(TeamRow):
    is_lead = serializers.BooleanField()


class NewTeam(TeamName):
    department = serializers.UUIDField(allow_null=True, required=False)
    can_ask = serializers.BooleanField(required=False)


class TeamChange(NewTeam):
    name = Name(required=False)


class Lead(serializers.Serializer):
    person = serializers.PrimaryKeyRelatedField(queryset=people.active())
    is_lead = serializers.BooleanField()


def _rows(found):
    """These teams with what is shown of them."""
    locale = current_locale()
    departments = Prefetch("department", Department.objects.labelled(locale))
    return found.labelled(locale).annotate(member_count=MEMBER_COUNT).prefetch_related(departments)


def _with_waiting(rows, user):
    """Only a person who can decide a request may learn the queue size."""
    allowed = teams.which(user.id, teams.CHOOSE_MEMBERS)
    pending = team_joins.pending().filter(team=OuterRef("pk")).order_by().values("team").annotate(total=Count("id"))
    return rows.annotate(waiting=Case(When(id__in=allowed, then=Coalesce(pending.values("total"), 0))))


def _answer(team, user, status=200):
    rows = _with_waiting(_rows(Team.objects), user)
    return Response(TeamRow(rows.get(id=team.id)).data, status=status)


def the_team(user, team_id, may):
    """Who may not see the team learns as little of it as if there were none."""
    team = get_object_or_404(teams.which(user.id, teams.SEE), id=team_id)
    if not teams.which(user.id, may).filter(id=team_id).exists():
        raise Refused()
    return team


def _department(user, department_id):
    """The one that a team is put into, or None for the organization. Refused before it is looked up, so the answer
    does not tell which departments there are."""
    if not teams.may_have(user.id, department_id):
        raise Refused()
    if department_id is None:
        return None
    return get_object_or_404(Department, id=department_id)


class TeamsView(BasePaginator, PzAPIView):
    """The teams that the caller is in, leads or manages."""

    access_rule = "custom"

    def get(self, request):
        leads = TeamMember.objects.filter(is_lead=True, user__in=people.active()).select_related("user")
        leads = Prefetch("members", leads.order_by(Lower("user__display_name"), "user"), to_attr="lead_rows")
        rows = _rows(teams.which(request.user.id, teams.SEE)).prefetch_related(leads)
        return self.paginate(
            request,
            queryset=_with_waiting(rows, request.user),
            on_results=lambda rows: TeamWithLeads(rows, many=True).data,
        )

    def post(self, request):
        body = NewTeam(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user) as ch:
            wanted["department"] = _department(request.user, wanted.get("department"))
            team = teams.create(ch, **wanted)
        return _answer(team, request.user, status=201)


class TeamView(PzAPIView):
    access_rule = "custom"

    def get(self, request, team_id):
        return _answer(the_team(request.user, team_id, teams.SEE), request.user)

    def patch(self, request, team_id):
        """What is left out stays as it is. Who moves a team may have it in both departments. A lead may switch asking
        to join on and off, and change nothing else of the team itself."""
        body = TeamChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        may = teams.CHOOSE_MEMBERS if set(wanted) <= {"can_ask"} else teams.MANAGE
        with changes.change(request.user) as ch:
            team = the_team(request.user, team_id, may)
            if "department" in wanted:
                wanted["department"] = _department(request.user, wanted["department"])
            teams.update(ch, team, **wanted)
        return _answer(team, request.user)

    def delete(self, request, team_id):
        with changes.change(request.user) as ch:
            teams.delete(ch, the_team(request.user, team_id, teams.MANAGE))
        return Response(status=204)


class TeamMembersView(MembersView):
    """Each row also says `is_lead`. `PATCH {person, is_lead}` makes a member a lead, or no lead any more."""

    access_rule = "custom"
    service = teams

    def patch(self, request, **kwargs):
        body = Lead(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            teams.set_lead(ch, self._place(), body.validated_data["person"], body.validated_data["is_lead"])
        return Response(status=204)

    def _place(self):
        may = teams.SEE if self.request.method in SAFE_METHODS else teams.CHOOSE_MEMBERS
        return the_team(self.request.user, self.kwargs["team_id"], may)

    def _members(self, team):
        leads = team.members.filter(user=OuterRef("pk"), is_lead=True)
        return super()._members(team).annotate(is_lead=Exists(leads))

    def _row(self, user):
        return super()._row(user) | {"is_lead": user.is_lead}


class OwnTeamsView(PzAPIView):
    """The teams that the caller is in, and whether they lead them."""

    access_rule = "self"

    def get(self, request):
        own = TeamMember.objects.filter(user=request.user)
        leads = own.filter(team=OuterRef("pk"), is_lead=True)
        rows = _rows(Team.objects.filter(id__in=own.values("team"))).annotate(is_lead=Exists(leads))
        return Response({"results": OwnTeam(_with_waiting(rows, request.user), many=True).data})
