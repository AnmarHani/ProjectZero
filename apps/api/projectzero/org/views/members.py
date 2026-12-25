# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Count, Q
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org import changes, people
from plane.db.models import User
from plane.utils.paginator import BasePaginator

# A deactivated person keeps their place, but is neither counted nor listed until they come back.
MEMBER_COUNT = Count("members", filter=Q(members__user__is_active=True))


class Addition(serializers.Serializer):
    person = serializers.PrimaryKeyRelatedField(queryset=people.active())
    reason = serializers.CharField(allow_blank=True, required=False)


class Removal(Addition):
    person = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())


class MembersView(BasePaginator, PzAPIView):
    """The members of a `model`, changed by `add_member` and `remove_member` of the module `service`."""

    model = None
    service = None

    def get(self, request, **kwargs):
        return self.paginate(
            request,
            queryset=self._members(self._place()).order_by(Lower("display_name"), "id"),
            on_results=lambda users: [self._row(user) for user in users],
        )

    def post(self, request, **kwargs):
        return self._change(Addition, self.service.add_member)

    def delete(self, request, **kwargs):
        return self._change(Removal, self.service.remove_member)

    def _change(self, serializer, write):
        body = serializer(data=self.request.data)
        body.is_valid(raise_exception=True)
        with changes.change(self.request.user, body.validated_data.get("reason")) as ch:
            write(ch, self._place(), body.validated_data["person"])
        return Response(status=204)

    def _members(self, place):
        return people.active().filter(id__in=place.members.values("user"))

    def _row(self, user):
        return {"id": user.id, "display_name": user.display_name}

    def _place(self):
        return get_object_or_404(self.model, id=self.kwargs[f"{self.model._meta.model_name}_id"])
