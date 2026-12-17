# SPDX-License-Identifier: AGPL-3.0-only

import logging

from django.http import JsonResponse

from orgdesk.core.errors import OdError, error_response, not_found_response
from orgdesk.org.gate import body, project
from orgdesk.org.gate.decisions import decision_for
from orgdesk.org.gate.patterns import class_of
from plane.license.api.permissions import InstanceAdminPermission

logger = logging.getLogger("orgdesk.gate")


class RouteGateMiddleware:
    """Closes every address without a decision, and checks the others before Plane's view runs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        route = request.resolver_match.route
        decision = decision_for(route, request.method)
        if decision is None:
            logger.error("Closed, because it has no decision: %s %s", request.method, route)
            return not_found_response(request)
        if decision.kind == "disabled":
            return not_found_response(request)

        is_open = decision.kind == "open" or getattr(class_of(view), "access_rule", None) == "open"
        if not is_open and not request.user.is_authenticated:
            # The same answer as Plane's, which sends the browser to the sign-in page.
            return JsonResponse({"detail": "Authentication credentials were not provided."}, status=401)
        if decision.kind == "console" and not InstanceAdminPermission().has_permission(request, None):
            return not_found_response(request)

        try:
            if decision.kind == "project":
                project.check(request, decision, kwargs)
            if decision.strip_keys or decision.force_keys:
                body.rewrite(request, decision.strip_keys, decision.force_keys)
        except OdError as error:
            return error_response(error, request)
        return None
