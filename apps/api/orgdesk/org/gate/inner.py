# SPDX-License-Identifier: AGPL-3.0-only

"""Calls an address of this server as the person of a request: through the same gate and the same view as a press on
the screen, so that every rule they check holds here too. `docs/design.md` 11.13, "Who runs the confirmed actions".

Only `orgdesk.ai.assistant.run` may use it, and a test names every importer.
"""

import io
import json

from django.core.handlers.wsgi import WSGIRequest
from django.core.serializers.json import DjangoJSONEncoder
from django.urls import Resolver404, resolve

from orgdesk.core.errors import not_found_response
from orgdesk.org.gate.middleware import RouteGateMiddleware

# What the call does not take from the request it is made for: its own body and anything that claims a mark.
_DROPPED = {"CONTENT_TYPE", "CONTENT_LENGTH", "QUERY_STRING", "wsgi.input", "HTTP_IDEMPOTENCY_KEY"}
# What the middleware put on that request: who the person is, their session and where they called from.
_KEPT = ("session", "od_client_ip", "od_ai_assisted", "_dont_enforce_csrf_checks")


def call(request, method, path, data=None, headers=None):
    """`(status, data)` of the address `path`, such as "/api/od/me/personal-tasks/".

    Call it inside `transaction.atomic()` and `tasks_after_commit()`, as `orgdesk.core.audit` and Plane's tasks expect.
    An address that does not exist answers like one that is closed.
    """
    outer = getattr(request, "_request", request)
    body = b"" if data is None else json.dumps(data, cls=DjangoJSONEncoder).encode()
    environ = {
        key: value for key, value in outer.META.items() if key not in _DROPPED and not key.startswith("HTTP_X_OD_")
    }
    environ |= {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": "",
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

    try:
        match = resolve(inner.path_info, getattr(outer, "urlconf", None))
    except Resolver404:
        return _answer(not_found_response(inner))
    inner.resolver_match = match
    response = RouteGateMiddleware(None).process_view(inner, match.func, match.args, match.kwargs)
    if response is None:
        response = match.func(inner, *match.args, **match.kwargs)
    return _answer(response)


def _answer(response):
    if hasattr(response, "render") and not response.is_rendered:
        response.render()
    data = getattr(response, "data", None)
    if data is None and response.get("Content-Type", "").startswith("application/json") and response.content:
        data = json.loads(response.content)
    return response.status_code, data
