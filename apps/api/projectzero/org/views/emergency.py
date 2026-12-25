# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.errors import Invalid, NotFound
from projectzero.core.permissions import ORG_EMERGENCY_USE
from projectzero.core.views import PzAPIView
from projectzero.org import emergency
from projectzero.org.views.grants import Reason


class EmergencyAccessView(PzAPIView):
    access_rule = ORG_EMERGENCY_USE

    def post(self, request, number):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        reason = body.validated_data.get("reason")
        if not reason:  # before the item is looked up, so that nobody tries numbers without leaving a trace
            raise Invalid("reason_required")
        issue = emergency.find_any(number)
        if not issue:
            raise NotFound()
        lent = emergency.grant(request.user, issue, reason)
        return Response({"expires_at": lent.expires_at, "kind": emergency.kind_of(issue)}, status=201)

    def delete(self, request, number):
        issue = emergency.find_any(number)
        if not issue:
            raise NotFound()
        emergency.end(request.user, issue)
        return Response(status=204)
