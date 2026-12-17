# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.errors import Conflict
from orgdesk.core.i18n import current_locale
from orgdesk.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, ORG_PEOPLE_MANAGE, ORGANIZATION
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, changes, people
from orgdesk.org.access import places, reach
from orgdesk.org.access.explain import ways_in
from orgdesk.org.models import Department, DepartmentMember, Group, GroupMember, Person
from orgdesk.org.views.grants import Reason
from plane.app.views.workspace.member import NON_GUEST_FIELDS, WorkSpaceMemberViewSet


class Od(serializers.Serializer):
    manager = serializers.PrimaryKeyRelatedField(queryset=people.active(), allow_null=True, required=False)


class MemberChange(Reason):
    """Plane also sends a `role`. Nobody reads it: everyone has the same one in the workspace."""

    od = Od(required=False)


class MembersView(OdAPIView, WorkSpaceMemberViewSet):
    """Plane's list of the people who work here. Each row has `od`, where everybody reads the `manager`.

    `departments`, `groups`, `roles` and `last_seen` are for those who manage people, and for the managers of a
    department about its members. Only those who manage people see who left, and only when they ask for it.
    """

    access_rule = "signed_in"
    write_rule = ORG_PEOPLE_MANAGE

    def get_queryset(self):
        rows = super().get_queryset()
        if "include_inactive" in self.request.query_params and self._manages_people():
            return rows
        # The projector may not have switched off the row of somebody who has just left.
        return rows.filter(is_active=True, member__is_active=True)

    def list(self, request, slug):
        answer = super().list(request, slug=slug)
        self._add_od(answer.data)
        return answer

    def partial_update(self, request, slug, pk):
        body = MemberChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.get("reason")) as ch:
            row = self._person()
            if "manager" in wanted.get("od", {}):
                people.set_manager(ch, row.member.od_person, wanted["od"]["manager"])
        answer = self.get_serializer(row, fields=NON_GUEST_FIELDS).data
        self._add_od([answer])
        return Response(answer)

    def destroy(self, request, slug, pk):
        self._person()
        raise Conflict("use_deactivate", message_key="people.use_deactivate")

    def _person(self):
        return get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"], member__is_bot=False)

    def _manages_people(self):
        return access.can(self.request.user.id, ORG_PEOPLE_MANAGE, {ORGANIZATION: True})

    def _add_od(self, rows):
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
            row["od"] = {"manager": manager and {"id": manager.id, "display_name": manager.display_name}}
            if person.user_id in told:
                row["od"] |= details[person.user_id] | {"last_seen": person.user.last_login_time}
            if sees_all:
                row["od"]["deactivated_at"] = person.deactivated_at

    def _details(self, user_ids, sees_all):
        """{user ID: {departments, groups, roles}}. The manager of a department is not told about places whose name
        they may not know. Those who manage people read that there is a role, with None for such a place."""
        locale = current_locale()
        departments, groups = defaultdict(list), defaultdict(list)
        for model, members, belongs_to in (
            (Department, DepartmentMember, departments),
            (Group, GroupMember, groups),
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
            held = dict.fromkeys((grant.role.label, places.key(grant.place)) for grant, _ in ways[user_id])
            return [
                {"label": label, "place_kind": place[0], "place_label": names.get(place)}
                for label, place in held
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
                "groups": [{"id": group.id, "label": group.label} for group in by_label(groups[user_id])],
                "roles": roles(user_id),
            }
            for user_id in user_ids
        }
