# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.permissions import ORG_OVERVIEW_READ
from projectzero.core.views import PzAPIView
from projectzero.ins import overview


class OverviewView(PzAPIView):
    access_rule = ORG_OVERVIEW_READ

    def get(self, request):
        return Response(overview.counts())
