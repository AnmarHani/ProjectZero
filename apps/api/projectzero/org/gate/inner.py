# SPDX-License-Identifier: AGPL-3.0-only

"""Calls an address of this server as the person of a request: through the same gate and the same view as a press on
the screen, so that every rule they check holds here too.

Only `projectzero.ai.assistant.run` and `projectzero.mcp.calls` may use it, and a test names every importer.
"""

import io
import json
import logging
from time import monotonic
from urllib.parse import quote

from django.core.handlers.wsgi import WSGIRequest
from django.core.serializers.json import DjangoJSONEncoder
from django.urls import Resolver404, resolve
from django.utils.http import urlencode

from projectzero.core.errors import not_found_response
from projectzero.org.gate.middleware import RouteGateMiddleware

# The one that holds a line for each request from outside.
logger = logging.getLogger("plane.api.request")

# What the call does not take from the request it is made for: its own body and anything that claims a mark.
_DROPPED = {"CONTENT_TYPE", "CONTENT_LENGTH", "QUERY_STRING", "wsgi.input", "HTTP_IDEMPOTENCY_KEY"}
# What the middleware put on that request: who the person is, how they signed in and where they called from.
_KEPT = ("session", "pz_signed_in_by", "pz_client_ip", "pz_ai_assisted", "_dont_enforce_csrf_checks")


def call(request, method, path, data=None, headers=None, query=None, public=None):
    """`(status, data)` of the address `path`, such as "/api/pz/me/personal-tasks/", with the parameters in `query`.
    `public` is what the caller knows it as, for the log.

    Call it inside `transaction.atomic()` and `tasks_after_commit()`, as `projectzero.core.audit` and Plane's tasks
    expect. An address that does not exist answers like one that is closed.
    """
    outer = getattr(request, "_request", request)
    body = b"" if data is None else json.dumps(data, cls=DjangoJSONEncoder).encode()
    environ = {
        key: value for key, value in outer.META.items() if key not in _DROPPED and not key.startswith("HTTP_X_PZ_")
    }
    environ |= {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": urlencode(query or {}, doseq=True),
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
    }
    # A request that came through the asynchronous server keeps its scheme elsewhere.
    environ.setdefault("wsgi.url_scheme", outer.scheme)
    for name, value in (headers or {}).items():
        environ[f"HTTP_{name.upper().replace('-', '_')}"] = value
    inner = WSGIRequest(environ)
    inner.user = request.user
    for name in _KEPT:
        if hasattr(outer, name):
            setattr(inner, name, getattr(outer, name))

    status, began = 500, monotonic()
    try:
        status, answer = _answer(_response(inner, getattr(outer, "urlconf", None)))
    finally:
        _log(inner, public or path, status, monotonic() - began)
    return status, answer


def _response(inner, urlconf):
    try:
        match = resolve(inner.path_info, urlconf)
    except Resolver404:
        return not_found_response(inner)
    inner.resolver_match = match
    response = RouteGateMiddleware(None).process_view(inner, match.func, match.args, match.kwargs)
    return match.func(inner, *match.args, **match.kwargs) if response is None else response


def _log(inner, path, status, seconds):
    """Neither the query nor the body: both can hold what somebody looked for or wrote."""
    path = quote(path)
    logger.info(
        "%s %s %s (inside)",
        inner.method,
        path,
        status,
        extra={
            "path": path,
            "method": inner.method,
            "status_code": status,
            "duration_ms": int(seconds * 1000),
            "user_id": inner.user.id,
        },
    )


def _answer(response):
    if hasattr(response, "render") and not response.is_rendered:
        response.render()
    data = getattr(response, "data", None)
    if data is None and response.get("Content-Type", "").startswith("application/json") and response.content:
        data = json.loads(response.content)
    return response.status_code, data
