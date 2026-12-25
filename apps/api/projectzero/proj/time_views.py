# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.proj import time_entries


class ItemTimeView(PzAPIView):
    """The item's time, and time added to it by hand."""

    access_rule = "custom"

    def get(self, request, issue_id):
        return Response(time_entries.item_time(request.user, issue_id))

    def post(self, request, issue_id):
        return Response(time_entries.add(request.user, issue_id, request.data), status=201)


class ItemTimerView(PzAPIView):
    """Starts a timer on the item."""

    access_rule = "custom"

    def post(self, request, issue_id):
        return Response(time_entries.start(request.user, issue_id, request.data), status=201)


class TimerView(PzAPIView):
    """The caller's open timers, and those stopped after 12 hours, for the top bar."""

    access_rule = "self"

    def get(self, request):
        return Response(time_entries.timer(request.user))


class TimerControlView(PzAPIView):
    access_rule = "self"
    action = None

    def post(self, request):
        return Response(time_entries.control(request.user, self.action, request.data))


class TimeEntryView(PzAPIView):
    """Changes or deletes one entry."""

    access_rule = "custom"

    def patch(self, request, entry_id):
        return Response(time_entries.change(request.user, entry_id, request.data))

    def delete(self, request, entry_id):
        time_entries.delete(request.user, entry_id)
        return Response(status=204)


class WeekView(PzAPIView):
    """The caller's own week."""

    access_rule = "self"

    def get(self, request):
        return Response(time_entries.week(request.user, request.query_params.get("start")))


class TimeLockView(PzAPIView):
    """The day up to which the project's time is locked. Who reads the project sees it; its managers set it.
    A department's queue answers as if it did not exist, whoever asks."""

    access_rule = "custom"

    def get(self, request, project_id):
        return Response(time_entries.lock_of(request.user, project_id))

    def put(self, request, project_id):
        return Response(time_entries.set_lock(request.user, project_id, request.data))
