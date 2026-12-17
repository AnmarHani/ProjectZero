# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from orgdesk.core import worktabs
from orgdesk.core.views import OdAPIView


class WorkTabsView(OdAPIView):
    """Personal tasks are not here: everybody has them, and their number is nobody else's business."""

    access_rule = "signed_in"

    def get(self, request):
        return Response(worktabs.of(request.user.id))
