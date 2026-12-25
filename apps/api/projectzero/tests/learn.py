# SPDX-License-Identifier: AGPL-3.0-only

"""Writes down what the addresses for programs take and answer, while tests call them.

    test-api.sh ours --learn projectzero/tests/contract/test_teams.py

It adds to `api/reference/learned.json`, so the tests of one new address are enough. It keeps the names and the kinds of
the fields and never a value. Afterwards `manage.py pz_api_reference` writes the reference anew.
"""

import fcntl
import json
from contextvars import ContextVar

from django.http import QueryDict

from projectzero.api.reference import learned, names, shapes
from projectzero.core import by_token
from projectzero.org.tokens import v1
from projectzero.org.tokens.outside import _GROUPS, FREE

# It has another answer for whoever is signed in to the app.
_ONLY_WITH_A_TOKEN = {"GET me"}
_now = ContextVar("call_that_is_written_down", default=None)
_found = {}


class _Asked(QueryDict):
    """Notes which parameters the view looks for."""

    def _note(self, key):
        if call := _now.get():
            call["asked"].add(key)

    def __getitem__(self, key):
        self._note(key)
        return super().__getitem__(key)

    def __contains__(self, key):
        self._note(key)
        return super().__contains__(key)

    def get(self, key, default=None):
        self._note(key)
        return super().get(key, default)

    def getlist(self, key, default=None):
        self._note(key)
        return super().getlist(key, default)


def _name_of(serializer):
    kind = type(serializer)
    return f"{kind.__module__}:{kind.__qualname__}"


def _of_what(data):
    call = _now.get()
    if data is call["query"] or isinstance(data, _Asked):
        return "query"
    if call["reads"]:
        return "query" if data.keys() <= call["query"].keys() else "part"
    sent = call["body"] or {}
    if data == sent or not data and not sent:
        return "body"
    # Some views add what the address says before they check it.
    more = isinstance(data, dict) and isinstance(sent, dict) and sent and sent.items() <= dict(data.items()).items()
    return "body" if more else "part"


def _watched(is_valid):
    def noted(self, *args, **kwargs):
        call = _now.get()
        if call is not None and self.parent is None and hasattr(self, "initial_data"):
            many = hasattr(self, "child")
            one = self.child if many else self
            call["checked"].append((_name_of(one), _of_what(self.initial_data), many, self.partial))
        return is_valid(self, *args, **kwargs)

    return noted


def _json(response):
    is_json = response.get("Content-Type", "").split(";")[0] == "application/json"
    if is_json and not getattr(response, "streaming", False) and response.content:
        return json.loads(response.content)


def _answering(get_response):
    def noted(self, request):
        try:
            body = request.body if request.content_type == "application/json" else b""
            body = json.loads(body) if body else None
        except (ValueError, RecursionError):
            body = None
        request.GET = _Asked(request.GET.urlencode())
        call = {"asked": set(), "checked": [], "body": body, "query": request.GET, "reads": request.method == "GET"}
        mark = _now.set(call)
        try:
            response = get_response(self, request)
        finally:
            _now.reset(mark)
        match = getattr(request, "resolver_match", None)
        row = match and v1.row_of(match.route, request.method)
        in_groups = "analytics" not in request.path and any(name in request.META["QUERY_STRING"] for name in _GROUPS)
        if row and request.method != "HEAD" and response.status_code < 400 and not in_groups:
            key = names.key_of(row)
            if key not in _ONLY_WITH_A_TOKEN or by_token.came_with_one(request):
                _note(key, call, response)
        return response

    return noted


def _note(key, call, response):
    data = _json(response)
    status = str(response.status_code)
    answer = {"type": response.get("Content-Type", "").split(";")[0] or None}
    if data is not None:
        answer["schema"] = shapes.of(data, FREE)
    found = {
        "answers": {status: answer},
        "asked": sorted(call["asked"]),
        "body": call["body"] and shapes.of(call["body"], FREE),
        "checked": [list(one) for one in sorted(set(call["checked"]))],
    }
    _found[key] = learned.joined(_found.get(key), found)


def start():
    from django.core.handlers.base import BaseHandler
    from rest_framework import serializers

    BaseHandler._get_response = _answering(BaseHandler._get_response)
    for kind in (serializers.BaseSerializer, serializers.ListSerializer):
        kind.is_valid = _watched(kind.__dict__["is_valid"])


def finish():
    """Several workers finish one after the other."""
    if not _found:
        return
    with open(learned.FILE, "r+", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        known = json.loads(file.read() or "{}")
        for key, found in _found.items():
            known[key] = learned.joined(known.get(key), found)
        file.seek(0)
        file.truncate()
        file.write(learned.text_of(known))
