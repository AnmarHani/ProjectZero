# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.org import tree


class TreeView(OdAPIView):
    """The places that the caller may open, for the sidebar."""

    access_rule = "self"

    def get(self, request):
        return Response(tree.of(request.user.id))
