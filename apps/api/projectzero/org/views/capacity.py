# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import NotFound
from projectzero.core.views import PzAPIView
from projectzero.org import capacity, changes


class Hours(serializers.Serializer):
    hours_per_week = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=168, allow_null=True
    )
    starts_on = serializers.DateField()


class CapacityView(PzAPIView):
    """The hours a week of one person. Whoever may not set them is told that there is no such person."""

    access_rule = "custom"

    def _answer(self, user_id):
        rows = capacity.of([user_id])[user_id]
        return Response(
            {
                "rows": [
                    {"starts_on": day, "hours_per_week": None if hours is None else float(hours)}
                    for day, hours in reversed(rows)
                ]
            }
        )

    def _check(self, request, user_id):
        if not capacity.may_set(request.user.id).filter(id=user_id).exists():
            raise NotFound()

    def get(self, request, user_id):
        self._check(request, user_id)
        return self._answer(user_id)

    def put(self, request, user_id):
        self._check(request, user_id)
        body = Hours(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            capacity.put(ch, user_id, body.validated_data["hours_per_week"], body.validated_data["starts_on"])
        return self._answer(user_id)
