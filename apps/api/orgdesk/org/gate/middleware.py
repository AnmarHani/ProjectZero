# SPDX-License-Identifier: AGPL-3.0-only

import logging

from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.http import JsonResponse

from orgdesk.core import audit
from orgdesk.core.after_commit import tasks_after_commit
from orgdesk.core.errors import OdError, error_response, not_found_response
from orgdesk.core.routing import DECLARED, OD_PREFIX
from orgdesk.org import totp
from orgdesk.org.gate import body, files, project
from orgdesk.org.gate.audit_actions import DESCRIBE
from orgdesk.org.gate.decisions import decision_for
from orgdesk.org.gate.patterns import class_of, methods_of
from plane.license.api.permissions import InstanceAdminPermission

logger = logging.getLogger("orgdesk.gate")

CONSOLE = "api/instances/"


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
        if decision.kind == "disabled" or _takes_away(route, request.method, view):
            return not_found_response(request)

        if route.startswith(CONSOLE) and request.user.is_authenticated and not totp.opened(request):
            request.user = AnonymousUser()  # for the console, because it asks for a code
        is_open = decision.kind == "open" or getattr(class_of(view), "access_rule", None) == "open"
        if not is_open and not request.user.is_authenticated:
            # The same answer as Plane's, which sends the browser to the sign-in page.
            return JsonResponse({"detail": "Authentication credentials were not provided."}, status=401)
        if decision.kind == "console" and not InstanceAdminPermission().has_permission(request, None):
            return not_found_response(request)

        try:
            if "X-OD-AI-Assisted" in request.headers:
                if not decision.ai_assisted:
                    raise OdError("ai_header_not_allowed", 400)
                request.od_ai_assisted = True
            strip_keys = decision.strip_keys
            if decision.kind == "project":
                project.check(request, decision, kwargs)
                if decision.list_strip_keys and project.is_list(kwargs):
                    strip_keys += decision.list_strip_keys
            files.check(request, route, kwargs)
            if strip_keys or decision.force_keys:
                body.rewrite(request, strip_keys, decision.force_keys)
        except OdError as error:
            return error_response(error, request)
        # Our own views record what they change themselves.
        if decision.audit and decision.kind != "od":
            return _recorded(decision.audit, request, view, args, kwargs)
        return None


def _takes_away(route, method, view):
    """An address of Plane that our view answers, without this method. It is as closed as any other."""
    if route not in DECLARED or route.startswith(OD_PREFIX):
        return False
    return ("GET" if method == "HEAD" else method) not in methods_of(view)


def _recorded(action, request, view, args, kwargs):
    """Answer with Plane's view, and save its change and the log entry together or not at all."""
    with transaction.atomic(), tasks_after_commit():
        entries_for = DESCRIBE[action](request, kwargs)
        response = view(request, *args, **kwargs)
        if response.status_code >= 400:
            transaction.set_rollback(True)
        else:
            for entry in entries_for(response):
                audit.record(action, actor=request.user, **entry)
    return response
