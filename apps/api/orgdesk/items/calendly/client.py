# SPDX-License-Identifier: AGPL-3.0-only

"""The only module that talks to Calendly (design 11.12, "Outgoing calls").

    with client.open(token) as calendly:
        me = calendly.me()

What leaves is the token in the `Authorization` header and the parameters of each call. Nothing about our people,
projects or work items. Neither the token nor an answer is ever logged; a failure is kept as a code and a status.
"""

import json
import logging
import os
import re
import time
from contextlib import contextmanager

import httpx

HOST = "https://api.calendly.com"
CONNECT_SECONDS = 10
ANSWER_SECONDS = 20
LARGEST_ANSWER = 2 * 1024 * 1024
LONGEST_WAIT = 60
# The largest page that Calendly is assumed to give (design 11.12, "Not verified").
PAGE = 100
# 5,000 event types. An organization with more is not one this was made for.
MOST_PAGES = 50

# In debug mode httpx writes every address with its parameters to the log.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

# What a URI in an answer may look like before it is used as a name. Never opened.
_UUID = r"[0-9A-Za-z-]{1,64}"
_URIS = {kind: re.compile(rf"{re.escape(HOST)}/{kind}/{_UUID}") for kind in ("users", "organizations", "event_types")}
_SCOPE = re.compile(r"[a-z_]{1,40}:[a-z_]{1,40}")
# A page token is sent back as a parameter, never as part of an address.
_PAGE_TOKEN = re.compile(r"[0-9A-Za-z_=-]{1,500}")
EVENT_TYPE_KINDS = ("solo", "group")

# For tests, which put a fake Calendly here. Nothing else sets it.
transport = None


class CalendlyError(Exception):
    """`token_refused`, `scope_missing` with `scopes`, `not_org_admin`, `unreachable` or `no_answer`."""

    def __init__(self, code, status=None, scopes=()):
        super().__init__(code)
        self.code = code
        self.status = status
        self.scopes = list(scopes)


def uri(value, kind):
    """A URI from an answer, if it is one of Calendly's of that kind. Anything else is no answer."""
    if isinstance(value, str) and _URIS[kind].fullmatch(value):
        return value
    raise CalendlyError("no_answer")


class Calendly:
    def __init__(self, http):
        self._http = http

    def me(self):
        """`{uri, name, organization}` of the user the token belongs to."""
        resource = self._get("/users/me").get("resource") or {}
        return {
            "uri": uri(resource.get("uri"), "users"),
            "name": _text(resource.get("name")),
            "organization": uri(resource.get("current_organization"), "organizations"),
        }

    def can_read_event_types(self, organization):
        """Asks for one event type of the whole organization, which only an owner's or an admin's token may."""
        self._get("/event_types", {"organization": uri(organization, "organizations"), "count": 1})

    def can_read_events(self, organization):
        """Asks for one meeting of the whole organization."""
        self._get("/scheduled_events", {"organization": uri(organization, "organizations"), "count": 1})

    def event_types(self, organization):
        """Every event type of the organization, deleted ones too: `{uri, name, owner, kind, active, deleted}`.

        A row whose URI is not one of Calendly's is left out, not followed."""
        params = {"organization": uri(organization, "organizations"), "count": PAGE}
        found = {}
        for _ in range(MOST_PAGES):
            body = self._get("/event_types", params)
            rows, token = _page(body)
            for row in rows:
                try:
                    found.setdefault(uri(row.get("uri"), "event_types"), row)
                except CalendlyError:
                    continue
            if not token:
                break
            params = {**params, "page_token": token}
        return [_event_type(address, row) for address, row in found.items()]

    def _get(self, path, params=None):
        for _ in range(3):
            try:
                with self._http.stream("GET", path, params=params) as answer:
                    body = _read(answer)
            except httpx.TransportError as error:
                code = "unreachable" if isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout)) else "no_answer"
                raise CalendlyError(code) from None
            wait = _wait(answer)
            if answer.status_code == 429:
                time.sleep(wait or LONGEST_WAIT)
                continue
            _refusal(answer.status_code, body)
            if wait:
                time.sleep(wait)
            return body
        raise CalendlyError("no_answer", 429)


@contextmanager
def open(token):  # noqa: A001 - it opens a connection, as `open` opens a file
    http = httpx.Client(
        base_url=HOST,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        timeout=httpx.Timeout(ANSWER_SECONDS, connect=CONNECT_SECONDS),
        # A redirect would lead to an address that an answer chose.
        follow_redirects=False,
        # Only the proxy that the deployment names for us, not one from the environment.
        trust_env=False,
        proxy=os.environ.get("OD_OUTBOUND_PROXY") or None,
        transport=transport,
    )
    with http:
        yield Calendly(http)


def _read(answer):
    """The JSON of an answer of at most 2 MB, or None."""
    size, parts = 0, []
    for part in answer.iter_bytes():
        size += len(part)
        if size > LARGEST_ANSWER:
            raise CalendlyError("no_answer", answer.status_code)
        parts.append(part)
    try:
        return json.loads(b"".join(parts))
    except ValueError:
        return None


def _wait(answer):
    """Seconds until Calendly takes calls again, when it says that none are left. At most a minute."""
    remaining = answer.headers.get("X-RateLimit-Remaining")
    if answer.status_code != 429 and remaining != "0":
        return 0
    try:
        return min(max(int(answer.headers.get("X-RateLimit-Reset", "")), 1), LONGEST_WAIT)
    except ValueError:
        return LONGEST_WAIT if answer.status_code == 429 else 0


def _refusal(status, body):
    if status == 401:
        raise CalendlyError("token_refused", status)
    if status == 403:
        body = body if isinstance(body, dict) else {}
        if str(body.get("title", "")).strip().lower() == "insufficient scope":
            details = body.get("details") if isinstance(body.get("details"), dict) else {}
            scopes = body.get("required_scopes") or details.get("required_scopes")
            scopes = scopes if isinstance(scopes, list) else []
            # They are shown to the admin, so only what a scope's name looks like.
            named = [scope for scope in scopes if isinstance(scope, str) and _SCOPE.fullmatch(scope)]
            raise CalendlyError("scope_missing", status, named[:10])
        raise CalendlyError("not_org_admin", status)
    if status != 200 or not isinstance(body, dict):
        raise CalendlyError("no_answer", status)


def _page(body):
    """The rows of a list and the token of the next page, if there is one."""
    rows = body.get("collection")
    pagination = body.get("pagination")
    if not isinstance(rows, list) or not isinstance(pagination or {}, dict):
        raise CalendlyError("no_answer")
    token = (pagination or {}).get("next_page_token")
    if token is not None and not (isinstance(token, str) and _PAGE_TOKEN.fullmatch(token)):
        raise CalendlyError("no_answer")
    return [row for row in rows if isinstance(row, dict)], token


def _event_type(address, row):
    profile = row.get("profile") if isinstance(row.get("profile"), dict) else {}
    return {
        "uri": address,
        "name": _text(row.get("name")),
        "owner": _text(profile.get("name")),
        "kind": row.get("kind") if row.get("kind") in EVENT_TYPE_KINDS else "",
        "active": row.get("active") is True,
        "deleted": bool(row.get("deleted_at")),
    }


def _text(value):
    return value.strip()[:200] if isinstance(value, str) else ""
