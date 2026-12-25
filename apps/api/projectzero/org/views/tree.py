# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org import tree


class TreeView(PzAPIView):
    """The places that the caller may open, for the sidebar."""

    access_rule = "self"

    def get(self, request):
        return Response(tree.of(request.user.id))
