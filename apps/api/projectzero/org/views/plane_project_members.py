# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from projectzero.core.errors import Conflict, Refused
from projectzero.core.permissions import PROJECT
from projectzero.core.views import PzAPIView
from projectzero.org import access, audience, changes, grants, people, roles
from projectzero.org.access import limits, read
from projectzero.org.access.explain import ways_in
from projectzero.org.audience import Kind
from projectzero.org.gate import project
from projectzero.org.gate.decisions import Decision
from projectzero.org.models import AudienceEntry, Role
from projectzero.org.views.grants import Entry, GrantRow, Reason
from projectzero.org.views.roles import RoleName
from plane.app.serializers import ProjectMemberRoleSerializer, ProjectMemberSerializer
from plane.app.views.project.member import ProjectMemberViewSet, _without_personal_fields
from plane.bgtasks.project_add_user_email_task import project_add_user_email
from plane.db.models import ProjectMember, User
from plane.utils.host import base_host

# The level that Plane's page sends -> the built-in role that gives it. Plane's admin of a project is its Manager.
LEVELS = {"5": "reader", "15": "editor", "20": "manager"}
# Anyone in the project reads the list. Who may change it does not depend on their level in Plane.
IN_THE_PROJECT = Decision("project", write_exempt=True)


class ProjectRole(serializers.PrimaryKeyRelatedField):
    """The ID of one of our roles, or a level of Plane."""

    queryset = Role.objects.all()

    def to_internal_value(self, value):
        key = LEVELS.get(str(value))
        return roles.builtin(key) if key else super().to_internal_value(value)


class NewMember(serializers.Serializer):
    member_id = serializers.PrimaryKeyRelatedField(queryset=people.active())
    role = ProjectRole()


class NewMembers(Reason):
    members = NewMember(many=True, allow_empty=False)


class NewAudience(Reason):
    audience = Entry()
    role = ProjectRole()


class NewRole(Reason):
    role = ProjectRole()


class ProjectMembersView(PzAPIView, ProjectMemberViewSet):
    """Plane's Members page of a project. The rows are what the projector wrote, and every change is one of grants.

    Each row has `pz`: {name, roles, via}. Where a role comes from and the `audiences` of the project name teams, so
    only those who decide about access here are told. For others both lists are empty.
    """

    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        project.check(request, IN_THE_PROJECT, kwargs)
        if request.method not in SAFE_METHODS and not self._decides():
            raise Refused()

    def list(self, request, slug, project_id):
        """Plane reads a list. With `?audiences=true` it is `results`, beside the teams and departments."""
        answer = super().list(request, slug=slug, project_id=project_id)
        self._add_pz(answer.data)
        if "audiences" in request.query_params:
            answer.data = {"results": answer.data, "audiences": self._audiences()}
        return answer

    def create(self, request, slug, project_id):
        if "audience" in request.data:
            return self._add_audience()
        wanted = self._body(NewMembers)
        with changes.change(request.user, wanted.get("reason")) as ch:
            for new in wanted["members"]:
                grants.grant(ch, new["role"], _only(new["member_id"].id), self._place)
        rows = ProjectMember.objects.filter(
            project=project_id, member__in=[new["member_id"] for new in wanted["members"]], is_active=True
        )
        for row in rows:
            project_add_user_email.delay(base_host(request=request, is_app=True), row.id, request.user.id)
        return Response(self._add_pz(ProjectMemberRoleSerializer(rows, many=True).data), status=201)

    def _add_audience(self):
        wanted = self._body(NewAudience)
        with changes.change(self.request.user, wanted.get("reason")) as ch:
            grant = grants.grant(ch, wanted["role"], audience.make([wanted["audience"]]), self._place)
        return Response(self._rows_of_grants(id=grant.id)[0], status=201)

    def partial_update(self, request, slug, project_id, pk):
        wanted = self._body(NewRole)
        with changes.change(request.user, wanted.get("reason")) as ch:
            row = self._row()
            given = grants.grant(ch, wanted["role"], _only(row.member_id), self._place)
            grants.revoke_by_name(ch, row.member_id, self._place, keep=given)
        row.refresh_from_db()
        answer = _without_personal_fields(ProjectMemberSerializer(row).data, row, request.user)
        return Response(answer | {"pz": self._pz([row.member_id])[row.member_id]})

    def destroy(self, request, slug, project_id, pk):
        with changes.change(request.user) as ch:
            user_id = self._row().member_id
            if not grants.revoke_by_name(ch, user_id, self._place) and access.tier(user_id, project_id):
                raise Conflict("access_through_team", message_key="access.access_through_team")
        return Response(status=204)

    @property
    def _place(self):
        return {PROJECT: self.kwargs["project_id"]}

    def _decides(self):
        return limits.may_decide(self.request.user.id, self._place)

    def _body(self, serializer):
        body = serializer(data=self.request.data)
        body.is_valid(raise_exception=True)
        return body.validated_data

    def _row(self):
        return get_object_or_404(
            ProjectMember, id=self.kwargs["pk"], project=self.kwargs["project_id"], is_active=True, member__is_bot=False
        )

    def _add_pz(self, rows):
        pz = self._pz([row["member"] for row in rows])
        for row in rows:
            row["pz"] = pz[row["member"]]
        return rows

    def _pz(self, user_ids):
        """{user ID: `pz`}. `via` has the role with each entry, because a person may have several roles."""
        ways, decides = ways_in(self._place), self._decides()
        names = dict(User.objects.filter(id__in=user_ids).values_list("id", "display_name"))
        return {
            user_id: {
                # The list of all people, which has the names too, is closed to a token for some projects.
                "name": names[user_id],
                "roles": RoleName({grant.role_id: grant.role for grant, _ in ways[user_id]}.values(), many=True).data,
                "via": [{**Entry(entry).data, "role": grant.role_id} for grant, entry in ways[user_id] if decides],
            }
            for user_id in user_ids
        }

    def _audiences(self):
        if not self._decides():
            return []
        # A service account is in no list of members, so whoever decides here finds it among these.
        no_person = AudienceEntry.objects.filter(~Q(kind=Kind.PERSON) | Q(user__pz_service_account__isnull=False))
        return self._rows_of_grants(audience__in=no_person.values("audience"), project=self.kwargs["project_id"])

    def _rows_of_grants(self, **which):
        return GrantRow(grants.with_names(read.live_grants().filter(**which)), many=True).data


def _only(user_id):
    return audience.make([{"kind": Kind.PERSON, "id": user_id}])
