# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.errors import Invalid
from orgdesk.core.views import OdAPIView
from orgdesk.items import meetings

MOST_ITEMS = 200


class MeetingsMetaView(OdAPIView):
    """Lets a list ask for nothing where the caller has no Meetings."""

    access_rule = "custom"

    def get(self, request):
        return Response({"type_id": meetings.meeting_type().issue_type_id, "in_use": meetings.in_use(request.user.id)})


class Items(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField())


class ReadMeetingsView(OdAPIView):
    """The Meetings among the rows on a screen."""

    access_rule = "custom"

    def post(self, request):
        body = Items(data=request.data)
        body.is_valid(raise_exception=True)
        ids = body.validated_data["ids"]
        if len(ids) > MOST_ITEMS:
            raise Invalid("too_many_ids", {"limit": MOST_ITEMS}, message_key="meetings.too_many_ids")
        found = meetings.read_for(request.user.id, set(ids))
        return Response({"meetings": {str(id): meeting for id, meeting in found.items()}})


class ItemMeetingView(OdAPIView):
    """Makes a work item a Meeting, or changes its time, place, join link and participants (FR-33.3)."""

    access_rule = "custom"

    def put(self, request, issue_id):
        return Response(meetings.write(request.user, issue_id, request.data))
