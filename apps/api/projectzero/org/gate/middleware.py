# SPDX-License-Identifier: AGPL-3.0-only

import logging

from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.http import JsonResponse

from projectzero.core import audit, by_token
from projectzero.core.after_commit import tasks_after_commit
from projectzero.core.errors import Conflict, PzError, error_response, not_found_response
from projectzero.core.routing import DECLARED, PZ_PREFIX
from projectzero.org import changes, password_tries, totp
from projectzero.org.gate import body, files, project
from projectzero.org.gate.audit_actions import DESCRIBE
from projectzero.org.gate.decisions import decision_for
from projectzero.org.gate.patterns import class_of, methods_of
from projectzero.org.tokens import signin
from plane.license.api.permissions import InstanceAdminPermission

logger = logging.getLogger("projectzero.gate")

CONSOLE = "api/instances/"


class RouteGateMiddleware:
    """Closes every address without a decision, and checks the others before Plane's view runs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        password_tries.remember(request, response)
        return response

    def process_view(self, request, view, args, kwargs):
        route = request.resolver_match.route
        decision = decision_for(route, request.method)
        if decision is None:
            logger.error("Closed, because it has no decision: %s %s", request.method, route)
            return not_found_response(request)
        if decision.kind == "disabled" or _takes_away(route, request.method, view):
            return not_found_response(request)

        if not hasattr(request, "pz_signed_in_by"):
            request.user = AnonymousUser()  # because nobody checked how this person signed in
        if by_token.came_with_one(request):
            try:
                signin.check(request, route)
            except PzError as error:
                return error_response(error, request)
        if route.startswith(CONSOLE) and request.user.is_authenticated and not totp.opened(request):
            request.user = AnonymousUser()  # for the console, because it asks for a code
        is_open = decision.kind == "open" or getattr(class_of(view), "access_rule", None) == "open"
        if not is_open and not request.user.is_authenticated:
            # The same answer as Plane's, which sends the browser to the sign-in page.
            return JsonResponse({"detail": "Authentication credentials were not provided."}, status=401)
        if decision.kind == "console" and not InstanceAdminPermission().has_permission(request, None):
            return not_found_response(request)

        if decision.project_only or decision.list_strip_keys:
            # Kind-sensitive Plane writes must see and act on the kind under the conversion lock.
            with transaction.atomic(), tasks_after_commit():
                changes.wait_for_others()
                response = _authorized(decision, request, view, args, kwargs)
                if response is None:
                    response = view(request, *args, **kwargs)
                if response.status_code >= 400:
                    transaction.set_rollback(True)
                return response
        return _authorized(decision, request, view, args, kwargs)


def _authorized(decision, request, view, args, kwargs):
    try:
        if "X-PZ-AI-Assisted" in request.headers:
            if not decision.ai_assisted:
                raise PzError("ai_header_not_allowed", 400)
            request.pz_ai_assisted = True
        strip_keys = decision.strip_keys
        if decision.kind == "project":
            project.check(request, decision, kwargs)
            if (decision.project_only or decision.list_strip_keys) and project.is_list(kwargs):
                if decision.project_only:
                    raise Conflict("list_has_no_cycles_or_modules", message_key="places.list_has_no_cycles_or_modules")
                strip_keys += decision.list_strip_keys
        files.check(request, request.resolver_match.route, kwargs)
        if strip_keys or decision.force_keys:
            body.rewrite(request, strip_keys, decision.force_keys)
    except PzError as error:
        return error_response(error, request)
    # Our own views record what they change themselves.
    if decision.audit and decision.kind != "pz":
        return _recorded(decision.audit, request, view, args, kwargs)
    return None


def _takes_away(route, method, view):
    """An address of Plane that our view answers, without this method. It is as closed as any other."""
    if route not in DECLARED or route.startswith(PZ_PREFIX):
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
