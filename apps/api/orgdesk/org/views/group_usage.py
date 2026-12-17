# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework.response import Response

from orgdesk.core.permissions import ORG_GROUPS_MANAGE
from orgdesk.core.views import OdAPIView
from orgdesk.org.access import usage
from orgdesk.org.models import Group


class GroupUsageView(OdAPIView):
    access_rule = ORG_GROUPS_MANAGE

    def get(self, request, group_id):
        group = get_object_or_404(Group, id=group_id)
        return Response(usage.shown_to(request.user.id, usage.uses_of(group)))
