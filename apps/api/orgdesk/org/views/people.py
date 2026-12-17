# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.i18n import LOCALES, locale_of
from orgdesk.core.permissions import ORG_PEOPLE_MANAGE
from orgdesk.core.views import OdAPIView
from orgdesk.org import changes, people
from orgdesk.org.models import Person
from plane.db.models import Profile, User


class PersonChange(serializers.Serializer):
    manager = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True, is_bot=False), allow_null=True, required=False
    )
    locale = serializers.ChoiceField(LOCALES, required=False)
    reason = serializers.CharField(allow_blank=True, required=False)


class PersonView(OdAPIView):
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
        return self._answer(user_id)

    def _person(self, user_id):
        people_only = Person.objects.filter(user__is_bot=False).select_related("user__profile", "manager")
        return get_object_or_404(people_only, user_id=user_id)

    def _answer(self, user_id):
        person = self._person(user_id)
        manager = person.manager
        return Response(
            {
                "id": person.user_id,
                "display_name": person.user.display_name,
                "email": person.user.email,
                "manager": manager and {"id": manager.id, "display_name": manager.display_name},
                "locale": locale_of(person.user),
            }
        )
