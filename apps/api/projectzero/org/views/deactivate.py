# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.permissions import ORG_PEOPLE_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes, deactivation
from plane.db.models import User


class Confirmation(serializers.Serializer):
    confirm = serializers.BooleanField(default=False)


class DeactivateView(PzAPIView):
    access_rule = ORG_PEOPLE_MANAGE

    def post(self, request, user_id):
        """Without `confirm`, say how much depends on the person and change nothing."""
        body = Confirmation(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            user = _person(user_id)
            if not body.validated_data["confirm"]:
                return Response(deactivation.preview(ch, user))
            deactivation.deactivate(ch, user)
        return Response(status=204)


class ReactivateView(PzAPIView):
    access_rule = ORG_PEOPLE_MANAGE

    def post(self, request, user_id):
        with changes.change(request.user) as ch:
            deactivation.reactivate(ch, _person(user_id))
        return Response(status=204)


def _person(user_id):
    return get_object_or_404(User.objects.filter(is_bot=False).select_related("pz_person"), id=user_id)
