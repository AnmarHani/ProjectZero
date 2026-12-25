# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Conflict
from projectzero.core.i18n import current_locale
from projectzero.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, ORG_PEOPLE_MANAGE, ORGANIZATION
from projectzero.core.views import PzAPIView
from projectzero.org import access, audience, changes, people
from projectzero.org.access import places, reach
from projectzero.org.access.explain import ways_in
from projectzero.org.models import Department, DepartmentMember, Person, Team, TeamMember
from projectzero.org.views.grants import Reason
from plane.app.views.workspace.member import NON_GUEST_FIELDS, WorkSpaceMemberViewSet

WIDEST_FIRST = {ORGANIZATION: 0, DEPARTMENT: 1}


class Pz(serializers.Serializer):
    manager = serializers.PrimaryKeyRelatedField(queryset=people.active(), allow_null=True, required=False)


class MemberChange(Reason):
    """Plane also sends a `role`. Nobody reads it: everyone has the same one in the workspace."""

    pz = Pz(required=False)


class MembersView(PzAPIView, WorkSpaceMemberViewSet):
    """Plane's list of the people who work here. Each row has `pz`, where everybody reads the `manager`.

    `departments`, `teams`, `roles` and `last_seen` are for those who manage people, and for the managers of a
    department about its members. Only those who manage people see who left, and only when they ask for it.
    """

    access_rule = "signed_in"
    write_rule = ORG_PEOPLE_MANAGE

    def get_queryset(self):
        rows = super().get_queryset().filter(member__is_bot=False)
        if "include_inactive" in self.request.query_params and self._manages_people():
            return rows
        # The projector may not have switched off the row of somebody who has just left.
        return rows.filter(is_active=True, member__is_active=True)

    def list(self, request, slug):
        answer = super().list(request, slug=slug)
        self._add_pz(answer.data)
        return answer

    def partial_update(self, request, slug, pk):
        body = MemberChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.get("reason")) as ch:
            row = self._person()
            if "manager" in wanted.get("pz", {}):
                people.set_manager(ch, row.member.pz_person, wanted["pz"]["manager"])
        answer = self.get_serializer(row, fields=NON_GUEST_FIELDS).data
        self._add_pz([answer])
        return Response(answer)

    def destroy(self, request, slug, pk):
        self._person()
        raise Conflict("use_deactivate", message_key="people.use_deactivate")

    def _person(self):
        return get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])

    def _manages_people(self):
        return access.can(self.request.user.id, ORG_PEOPLE_MANAGE, {ORGANIZATION: True})

    def _add_pz(self, rows):
        """The same few queries for any number of people."""
        persons = Person.objects.select_related("user", "manager")
        found = persons.in_bulk([row["member"]["id"] for row in rows])
        sees_all = self._manages_people()
        if sees_all:
            told = set(found)
        else:
            managed = [place[DEPARTMENT] for place in access.places_with(self.request.user.id, DEPT_MEMBERS_MANAGE)]
            told = set(DepartmentMember.objects.filter(department__in=managed).values_list("user", flat=True))
        details = self._details(told, sees_all) if told else {}

        for row in rows:
            person = found[row["member"]["id"]]
            manager = person.manager
            row["pz"] = {"manager": manager and {"id": manager.id, "display_name": manager.display_name}}
            if person.user_id in told:
                row["pz"] |= details[person.user_id] | {"last_seen": person.user.last_login_time}
            if sees_all:
                row["pz"]["deactivated_at"] = person.deactivated_at

    def _details(self, user_ids, sees_all):
        """{user ID: {departments, teams, roles}}. The manager of a department is not told about places whose name
        they may not know. Those who manage people read that there is a role, with None for such a place."""
        locale = current_locale()
        departments, teams = defaultdict(list), defaultdict(list)
        for model, members, belongs_to in (
            (Department, DepartmentMember, departments),
            (Team, TeamMember, teams),
        ):
            labelled = model.objects.labelled(locale).in_bulk()
            of_them = members.objects.filter(user__in=user_ids)
            for user_id, id in of_them.values_list("user", model._meta.model_name):
                belongs_to[user_id].append(labelled[id])

        ways = ways_in()
        named = {places.key(grant.place) for user_id in user_ids for grant, _ in ways[user_id]}
        named |= {(DEPARTMENT, department.id) for rows in departments.values() for department in rows}
        names = reach.known(reach.reach(self.request.user.id), list(named))

        def roles(user_id):
            # What everyone has says nothing about this person, and there is one of it for every request type.
            own = (grant for grant, entry in ways[user_id] if entry.kind != audience.Kind.EVERYONE)
            held = dict.fromkeys((grant.role.label, places.key(grant.place)) for grant in own)
            return [
                {"label": label, "place_kind": place[0], "place_label": names.get(place)}
                for label, place in sorted(held, key=lambda one: WIDEST_FIRST.get(one[1][0], len(WIDEST_FIRST)))
                if sees_all or place in names
            ]

        def by_label(rows):
            return sorted(rows, key=lambda row: row.label)

        return {
            user_id: {
                "departments": [
                    {"id": department.id, "code": department.code, "label": department.label}
                    for department in by_label(departments[user_id])
                    if sees_all or (DEPARTMENT, department.id) in names
                ],
                "teams": [{"id": team.id, "label": team.label} for team in by_label(teams[user_id])],
                "roles": roles(user_id),
                **({"is_owner": any(grant.role.key == "owner" for grant, _ in ways[user_id])} if sees_all else {}),
            }
            for user_id in user_ids
        }
