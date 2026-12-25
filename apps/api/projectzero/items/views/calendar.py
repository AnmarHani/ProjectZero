# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""One searchable directory for hosted, attended and shared meetings."""

from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.items import calendar, meetings
from projectzero.org import people


class Appointment(serializers.Serializer):
    id = serializers.UUIDField(required=False)
    title = serializers.CharField(max_length=255)
    starts_at = serializers.CharField(max_length=64)
    ends_at = serializers.CharField(max_length=64)
    place = serializers.CharField(allow_blank=True, default="", max_length=meetings.LONGEST_PLACE)
    join_url = serializers.CharField(allow_blank=True, default="", max_length=2000)
    attendee_ids = serializers.ListField(child=serializers.UUIDField(), max_length=meetings.MAX_PEOPLE, default=list)


class NewAppointment(Appointment):
    id = serializers.UUIDField()


class CalendarView(PzAPIView):
    access_rule = "self"

    def get(self, request):
        start, end = calendar.interval(request.query_params.get("start"), request.query_params.get("end"))
        return Response(calendar.directory(request.user, start, end))

    def post(self, request):
        body = NewAppointment(data=request.data)
        body.is_valid(raise_exception=True)
        data, created = calendar.create(request.user, body.validated_data)
        return Response(data, status=201 if created else 200)


class AppointmentView(PzAPIView):
    access_rule = "self"

    def put(self, request, meeting_id):
        body = Appointment(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(calendar.update(request.user, meeting_id, body.validated_data))

    @transaction.atomic
    def delete(self, request, meeting_id):
        calendar.owned(request.user, meeting_id).delete()
        return Response(status=204)


class CalendarShareView(PzAPIView):
    access_rule = "self"

    def put(self, request, viewer_id):
        calendar.set_share(request.user.id, viewer_id, True)
        return Response(status=204)

    def delete(self, request, viewer_id):
        calendar.set_share(request.user.id, viewer_id, False)
        return Response(status=204)


class MeetingPeopleView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        if request.query_params.get("calendars") == "1":
            owners = [request.user, *calendar.shared_by(request.user.id)]
            return Response({"results": [calendar.label(person) for person in owners]})
        term = request.query_params.get("q", "").strip()[:100]
        users = people.active().exclude(pk=request.user.id)
        for word in term.split()[:5]:
            users = users.filter(
                Q(display_name__icontains=word) | Q(first_name__icontains=word) | Q(last_name__icontains=word)
            )
        return Response({"results": [calendar.label(p) for p in users.order_by("display_name", "pk")[:250]]})
