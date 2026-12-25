# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.ins import example


class ExampleView(PzAPIView):
    """A project, a request and a dashboard to try things with, and taking them out again."""

    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response({"example": example.shown(request.user.id)})

    def post(self, request):
        example.create(request.user)
        return Response({"example": example.shown(request.user.id)}, status=201)

    def delete(self, request):
        example.remove(request.user)
        return Response(status=204)
