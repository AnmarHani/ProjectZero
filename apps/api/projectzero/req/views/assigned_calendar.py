# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The two sources beside the reader's own task list in Assigned to me."""

from datetime import timedelta

from django.db.models import Q
from django.db.models.functions import Coalesce
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import zones
from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.items import calendar
from projectzero.req import queues, resolve_rows

PAGE_SIZE = 500


class CalendarQuery(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, max_value=10**6, default=1)
    shared = serializers.ChoiceField(choices=("0", "1"), default="0")


def _requests(user, start, end):
    # Stored dates are local days. Only an undated request uses the instant when it opened.
    zone = zones.of(user)
    first = start.astimezone(zone).date()
    last = (end - timedelta(microseconds=1)).astimezone(zone).date()
    return (
        resolve_rows.to_resolve(user.id)
        .filter(is_mine=True, opened_at__isnull=False)
        .alias(day=Coalesce("issue__target_date", "issue__start_date"))
        .filter(Q(day__range=(first, last)) | Q(day=None, opened_at__gte=start, opened_at__lt=end))
        .select_related("issue__project")
    )


def _request_row(row):
    return {
        "id": row.pk,
        "number": queues.number(row.issue),
        "title": row.issue.name,
        "start_date": row.issue.start_date,
        "target_date": row.issue.target_date,
        "opened_at": row.opened_at,
    }


class AssignedCalendarView(PzAPIView):
    access_rule = "self"

    def get(self, request):
        params = request.query_params
        user = request.user
        options = CalendarQuery(data=params)
        try:
            options.is_valid(raise_exception=True)
            start, end = calendar.interval(params.get("start"), params.get("end"))
            assigned = _requests(user, start, end)
        except (Invalid, serializers.ValidationError, OverflowError):
            raise Invalid(message_key="meetings.invalid_calendar") from None
        grants = set()
        if options.validated_data["shared"] == "1":
            grants = {str(pk) for pk in calendar.shared_by(user.id).values_list("pk", flat=True)}
        appointments = calendar.appointments(user, start, end, grants).filter(cancelled_at=None)
        appointments = appointments.exclude(issue__state__group="cancelled")
        offset = (options.validated_data["page"] - 1) * PAGE_SIZE
        page = slice(offset, offset + PAGE_SIZE + 1)
        meetings = list(appointments[page])
        requests = list(assigned[page])
        return Response(
            {
                "meetings": calendar.meeting_rows(meetings[:PAGE_SIZE], user, grants),
                "requests": [_request_row(row) for row in requests[:PAGE_SIZE]],
                "has_more": len(meetings) > PAGE_SIZE or len(requests) > PAGE_SIZE,
            }
        )
