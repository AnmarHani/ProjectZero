# SPDX-License-Identifier: AGPL-3.0-only

"""The one way from a tool to anything of the organization: an address for programs, called with the same token.

So the areas, the places and every right hold by themselves, and each call counts for the limit. A test keeps the tools
from reading anything else.
"""

import re
from functools import cache

from django.db import transaction
from django.http import QueryDict
from django.urls import resolve

from projectzero.api.reference import operations
from projectzero.api.reference.names import path_of
from projectzero.core import by_token, i18n
from projectzero.core.after_commit import tasks_after_commit
from projectzero.org.gate import inner
from projectzero.org.tokens import addresses, outside, signin, v1
from projectzero.org.workspace import the_workspace

_CODE = re.compile(r"[a-z0-9_]{1,60}")
# How the sentence of an address begins that deletes, or that sees to it. The method does not say it: "Takes a role away
# again" is a DELETE, and "Deletes the work items of an import" is a POST.
_DELETES = re.compile(r"Deletes\b|(Agrees|Asks)\b.*\bto delete\b")
# How many rows a call of an agent gets when it does not say so.
ROWS = 20
_ROWS = {(row.public, row.method): row for row in v1.ROWS.values()}


def deletes(operation):
    """Whether an address of the reference deletes something."""
    return operation["level"] == "write" and bool(_DELETES.match(operation["summary"]["en"]))


@cache
def _deleting():
    return {(one["method"], one["path"]): one["summary"]["en"] for one in operations() if deletes(one)}


class Stop(Exception):
    """A tool ends here, and nothing it did stays. `error` and `next` are ours; what people wrote goes in `content`."""

    def __init__(self, error, next=None, content=None):
        super().__init__(error)
        self.error, self.next, self.content = error, next, content


def may(method, public):
    """Whether the token opens the address, given as in the table: `requests/<str:ref>`. The person still needs the
    right to what is asked for."""
    row, used = _ROWS[public, method], by_token.current()
    return all(by_token.allows(area, row.level) for area in row.areas) and (used.places is None or row.limited)


class Calls:
    """Nothing is deleted through it until `may_delete` is set, which only `call_api` does, with the word of the
    agent that its person agreed."""

    def __init__(self, request):
        self.request, self.slug, self.may_delete = request, the_workspace().slug, False

    def send(self, method, path, query=None, body=None):
        """`(status, data)`. A refused call leaves nothing behind."""
        signin.count(by_token.current().id)
        inside = self._inside(method, path)
        row = v1.ROWS[resolve(inside).route, method]
        about = _deleting().get((method, path_of(row)))
        # A token without the area hears that instead, before anybody is asked.
        if about and not self.may_delete and may(method, row.public):
            raise Stop(
                f"This deletes something, and nothing was done yet. The address: {about}",
                "Ask the person you work for. If they agree, call again with agreed=true.",
            )
        with transaction.atomic(), tasks_after_commit():
            status, data = inner.call(
                self.request, method, inside, body, query=query, public=f"/{v1.PREFIX}{path.removesuffix('/')}"
            )
            if status >= 400:
                transaction.set_rollback(True)
        return status, data

    def _inside(self, method, path):
        found = addresses.find(f"/{v1.PREFIX}{path}", self.slug)
        if not found:
            raise Stop(f"There is no address {method} {path}.", "Search it with look_up_api.")
        if method not in found:
            raise Stop(f"{path} does not take {method}. It takes {', '.join(sorted(found))}.")
        return found[method]

    def ask(self, method, path, query=None, body=None):
        """The answer, or `Stop` with what the agent can do about it."""
        status, data = self.send(method, path, query, body)
        if status >= 400:
            raise refusal(status, data)
        return data

    def as_program(self, method, path, query=None, body=None):
        """`(status, data)` in the form of the reference, with its one way to page, for a call that an agent wrote."""
        asked = QueryDict(mutable=True)
        for name, value in ({"limit": ROWS} | (query or {})).items():
            several = value if isinstance(value, list) and name not in ("limit", "cursor") else [value]
            asked.setlist(name, [str(one).lower() if isinstance(one, bool) else str(one) for one in several])
        question = outside.asked(asked, self._inside(method, path))
        status, data = self.send(method, path, dict(asked.lists()), body)
        if status >= 400:
            return status, outside.refused(status, data, i18n.current_locale())
        return status, None if data is None else outside.shown(data, question, pages=method == "GET")

    def get(self, path, **query):
        return self.ask("GET", path, {name: value for name, value in query.items() if value not in (None, "")})


def refusal(status, data):
    code = data.get("code") if isinstance(data, dict) else None
    details = data.get("details") if isinstance(data, dict) else None
    if status == 404:
        return Stop("Not found: it does not exist, or this token may not see it.", "Use find to look for it.")
    if code == "area_not_given":
        needed = " and ".join(f"{area} ({level})" for area, level in details["areas"].items())
        return Stop(f"This token was not given the area {needed}.", "Whoever made the token can add it.")
    if code == "closed_to_limited":
        return Stop(
            "This address does not work with a token that is limited to chosen places.",
            "Ask for one project instead of the whole organization.",
        )
    if status == 403:
        return Stop("The account of this token has no right to do this.", content=data)
    if status >= 500:
        return Stop("The server failed at this, and nothing was changed.", "Try it once more, then tell the person.")
    # A view could hand on what somebody else wrote, and nothing of that may stand beside our words.
    known = f" ({code})" if isinstance(code, str) and _CODE.fullmatch(code) else ""
    return Stop(f"The server refused this with status {status}{known}.", "The reason is in content.", data)
