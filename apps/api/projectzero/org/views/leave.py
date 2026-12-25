# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.permissions import ORG_PEOPLE_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes, leave, people
from plane.db.models import User


class LeaveChange(serializers.Serializer):
    starts_on = serializers.DateField()
    ends_on = serializers.DateField()
    stand_in = serializers.PrimaryKeyRelatedField(queryset=people.active(), allow_null=True, default=None)
    reason = serializers.CharField(allow_blank=True, required=False)


class _LeaveView(PzAPIView):
    def get(self, request, **named):
        return self._answer(self._user(**named))

    def put(self, request, **named):
        user = self._user(**named)
        body = LeaveChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.pop("reason", None)) as ch:
            leave.save(ch, user, **wanted)
        return self._answer(user)

    def delete(self, request, **named):
        user = self._user(**named)
        with changes.change(request.user) as ch:
            leave.end(ch, user)
        return self._answer(user)

    def _answer(self, user):
        row, away = leave.current(user), leave.on_leave()
        if row is None:
            return Response({"leave": None})
        now = user.id in away
        # The one whom requests go to first. Who else may decide depends on the request.
        first = next(iter(leave.decides_for(user.id, away)), None) if now else None
        return Response(
            {
                "leave": {
                    "starts_on": row.starts_on,
                    "ends_on": row.ends_on,
                    "stand_in": _person(row.stand_in),
                    "now": now,
                    "decides": _person(User.objects.filter(id=first).first()),
                }
            }
        )


class MyLeaveView(_LeaveView):
    access_rule = "self"

    def _user(self):
        return self.request.user


class PersonLeaveView(_LeaveView):
    access_rule = ORG_PEOPLE_MANAGE

    def _user(self, user_id):
        return get_object_or_404(people.active(), id=user_id)


class AwayView(PzAPIView):
    """Who is away today and until when, for wherever somebody is chosen. Nothing of a leave that has not begun, and
    not who decides meanwhile."""

    access_rule = "signed_in"

    def get(self, request):
        away = leave.on_leave().values()
        return Response({"results": [{"id": row.user_id, "until": row.ends_on} for row in away]})


def _person(user):
    return user and {"id": user.id, "display_name": user.display_name}
