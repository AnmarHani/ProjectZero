# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.req import overview


class RequestsOverviewView(PzAPIView):
    access_rule = "self"

    def get(self, request):
        return Response({"results": overview.by_department(request.user.id)})
