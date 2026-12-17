# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from orgdesk.core.errors import Invalid, NotFound
from orgdesk.core.permissions import ORG_EMERGENCY_USE
from orgdesk.core.views import OdAPIView
from orgdesk.org import emergency
from orgdesk.org.views.grants import Reason


class EmergencyAccessView(OdAPIView):
    access_rule = ORG_EMERGENCY_USE

    def post(self, request, number):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        reason = body.validated_data.get("reason")
        if not reason:  # before the item is looked up, so that nobody tries numbers without leaving a trace
            raise Invalid("reason_required")
        issue = emergency.find(number)
        if not issue:
            raise NotFound()
        return Response({"expires_at": emergency.grant(request.user, issue, reason).expires_at}, status=201)
