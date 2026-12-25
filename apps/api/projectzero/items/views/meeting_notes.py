# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.items import meeting_notes


class Action(serializers.Serializer):
    id = serializers.UUIDField()
    text = serializers.CharField(max_length=meeting_notes.ACTION_TEXT_LIMIT)


class Notes(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    description = serializers.CharField(allow_blank=True, max_length=meeting_notes.TEXT_LIMIT, trim_whitespace=False)
    agenda = serializers.CharField(allow_blank=True, max_length=meeting_notes.TEXT_LIMIT, trim_whitespace=False)
    outcomes = serializers.CharField(allow_blank=True, max_length=meeting_notes.TEXT_LIMIT, trim_whitespace=False)
    actions = Action(many=True, max_length=meeting_notes.ACTION_LIMIT)


class Task(serializers.Serializer):
    project_id = serializers.UUIDField()
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(allow_blank=True, default="", max_length=meeting_notes.TEXT_LIMIT)


class MeetingNotesView(PzAPIView):
    access_rule = "self"

    def get(self, request, meeting_id):
        return Response(meeting_notes.read(request.user, pk=meeting_id))

    def put(self, request, meeting_id):
        body = Notes(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(meeting_notes.save(request.user, meeting_id, body.validated_data))


class ItemMeetingNotesView(PzAPIView):
    access_rule = "self"

    def get(self, request, issue_id):
        return Response(meeting_notes.read(request.user, issue_id=issue_id))


class MeetingFollowUpView(PzAPIView):
    access_rule = "self"

    def post(self, request, meeting_id, action_id):
        body = Task(data=request.data)
        body.is_valid(raise_exception=True)
        notes, created = meeting_notes.convert(request.user, meeting_id, action_id, body.validated_data)
        return Response(notes, status=201 if created else 200)
