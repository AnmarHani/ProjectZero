# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.views import PzAPIView
from projectzero.org import access
from projectzero.org.access import limits, places, reach
from projectzero.org.access.explain import explain
from projectzero.org.models import Person
from projectzero.org.views.grants import Entry, GrantedBy, Place
from projectzero.org.views.roles import RoleName


class Question(serializers.Serializer):
    person = serializers.UUIDField()
    place = Place(required=False)
    item = serializers.UUIDField(required=False)


class Reason(serializers.Serializer):
    kind = serializers.CharField()
    grant = serializers.UUIDField()
    place = Place()
    # None for a place whose name the caller may not know.
    label = serializers.CharField()
    role = RoleName()
    via = Entry()
    by = GrantedBy()
    since = serializers.DateTimeField()
    until = serializers.DateTimeField()


class ExplainView(PzAPIView):
    """Why a person has access, for those who decide about the place. Asked about the organization, everywhere."""

    access_rule = "custom"

    def get(self, request):
        question = Question(data=request.query_params)
        question.is_valid(raise_exception=True)
        place, item_id = (question.validated_data.get(name) for name in ("place", "item"))
        if item_id:
            # Also for an org admin: the answer would tell who is involved in an item that is closed to them.
            if not access.can_open(request.user.id, item_id):
                raise NotFound()
            place = places.of_issue(item_id)
        if not place:
            raise Invalid(details={"fields": {"place": ["required"]}})
        if not limits.may_decide(request.user.id, place):
            raise Refused()
        if not item_id and not places.exists(place):
            raise NotFound()
        person_id = question.validated_data["person"]
        get_object_or_404(Person, user=person_id, user__is_bot=False)

        reasons = explain(person_id, place=place, item_id=item_id)
        names = reach.known(reach.reach(request.user.id), [places.key(reason["place"]) for reason in reasons])
        for reason in reasons:
            reason["label"] = names.get(places.key(reason["place"]))
        return Response({"reasons": Reason(reasons, many=True).data})
