# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from orgdesk.core.permissions import ORG_OVERVIEW_READ
from orgdesk.core.views import OdAPIView
from orgdesk.ins import overview


class OverviewView(OdAPIView):
    access_rule = ORG_OVERVIEW_READ

    def get(self, request):
        return Response(overview.counts())
