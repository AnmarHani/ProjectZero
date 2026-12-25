# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import hooks
from projectzero.core.i18n import LOCALES, current_locale, locale_of
from projectzero.core.permissions import ORG_PEOPLE_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes, departments, people, teams
from projectzero.org.models import Department, Person, Team
from projectzero.org.views.departments import DepartmentName
from projectzero.org.views.teams import TeamName
from plane.db.models import Profile

# What a person belongs to -> its model, its service, and how it is shown.
BELONGS_TO = {"departments": (Department, departments, DepartmentName), "teams": (Team, teams, TeamName)}


class PersonChange(serializers.Serializer):
    manager = serializers.PrimaryKeyRelatedField(queryset=people.active(), allow_null=True, required=False)
    locale = serializers.ChoiceField(LOCALES, required=False)
    departments = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), many=True, required=False)
    teams = serializers.PrimaryKeyRelatedField(queryset=Team.objects.all(), many=True, required=False)
    reason = serializers.CharField(allow_blank=True, required=False)


class PersonView(PzAPIView):
    access_rule = "signed_in"
    write_rule = ORG_PEOPLE_MANAGE

    def get(self, request, user_id):
        return self._answer(user_id)

    def patch(self, request, user_id):
        body = PersonChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.get("reason")) as ch:
            person = self._person(user_id)
            if "manager" in wanted:
                people.set_manager(ch, person, wanted["manager"])
            if "locale" in wanted:
                Profile.objects.update_or_create(user=person.user, defaults={"language": wanted["locale"]})
            for key, (model, service, _) in BELONGS_TO.items():
                if key in wanted:
                    before, after = set(model.objects.filter(members__user=person.user)), set(wanted[key])
                    for added in after - before:
                        service.add_member(ch, added, person.user)
                    for removed in before - after:
                        service.remove_member(ch, removed, person.user)
        return self._answer(user_id)

    def _person(self, user_id):
        people_only = Person.objects.filter(user__is_bot=False).select_related("user__profile", "manager")
        return get_object_or_404(people_only, user_id=user_id)

    def _answer(self, user_id):
        person = self._person(user_id)
        manager = person.manager
        answer = {
            "id": person.user_id,
            "display_name": person.user.display_name,
            "email": person.user.email,
            "manager": manager and {"id": manager.id, "display_name": manager.display_name},
            "locale": locale_of(person.user),
        }
        # Who belongs to what is not for everybody to read.
        if hooks.call("can", self.request.user.id, ORG_PEOPLE_MANAGE, {"organization": True}, default=False):
            for key, (model, _, serializer) in BELONGS_TO.items():
                rows = model.objects.labelled(current_locale()).filter(members__user=user_id)
                answer[key] = serializer(rows, many=True).data
        return Response(answer)
