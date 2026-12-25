# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework.response import Response

from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.proj import schedule


class TimelineView(PzAPIView):
    access_rule = "custom"

    def post(self, request):
        data = request.data
        action = data.get("action") if isinstance(data, dict) else None
        if action == "read":
            return Response(schedule.read(request.user, data))
        if action in ("link", "unlink"):
            return Response(schedule.link(request.user, data, remove=action == "unlink"))
        if action in ("preview", "move"):
            return Response(schedule.move(request.user, data, preview=action == "preview"))
        raise Invalid("invalid_schedule", message_key="timeline.invalid_schedule")
