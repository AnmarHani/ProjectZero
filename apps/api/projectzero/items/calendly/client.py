# SPDX-License-Identifier: AGPL-3.0-only

"""The only module that talks to Calendly ("Outgoing calls").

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
from datetime import UTC, datetime

import httpx

HOST = "https://api.calendly.com"
CONNECT_SECONDS = 10
ANSWER_SECONDS = 20
LARGEST_ANSWER = 2 * 1024 * 1024
LONGEST_WAIT = 60
# The largest page that Calendly is assumed to give ("Not verified").
PAGE = 100
# 5,000 event types. An organization with more is not one this was made for.
MOST_PAGES = 50
# 20,000 meetings in 60 days, three times what 250 people with three bookings a week have.
MOST_EVENT_PAGES = 200
# Kept of each meeting: the hosts and guests named, as `meetings.MAX_PEOPLE`.
MOST_PEOPLE = 50

# In debug mode httpx writes every address with its parameters to the log.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

# What a URI in an answer may look like before it is used as a name. Never opened.
_UUID = r"[0-9A-Za-z-]{1,64}"
_URIS = {
    kind: re.compile(rf"{re.escape(HOST)}/{kind}/{_UUID}")
    for kind in ("users", "organizations", "event_types", "scheduled_events")
}
# The invitee a rescheduled one became: the meeting it is in is the first group.
_NEW_INVITEE = re.compile(rf"({re.escape(HOST)}/scheduled_events/{_UUID})/invitees/{_UUID}")
CANCELLERS = ("host", "invitee")
_SCOPE = re.compile(r"[a-z_]{1,40}:[a-z_]{1,40}")
# A page token is sent back as a parameter, never as part of an address.
_PAGE_TOKEN = re.compile(r"[0-9A-Za-z_=-]{1,500}")
EVENT_TYPE_KINDS = ("solo", "group")
# Calendly's kinds of location. The number of a call is never read, and neither is what
# the person who booked typed for "ask_invitee", which may be their number.
CONFERENCES = (
    "google_conference",
    "zoom",
    "zoom_conference",
    "gotomeeting",
    "microsoft_teams_conference",
    "webex_conference",
)
CALLS = ("outbound_call", "inbound_call")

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
        resource = self._get("/users/me").get("resource")
        if not isinstance(resource, dict):
            raise CalendlyError("no_answer")
        return {
            "uri": uri(resource.get("uri"), "users"),
            "name": _text(resource.get("name")),
            "organization": uri(resource.get("current_organization"), "organizations"),
        }

    def can_read_event_types(self, organization):
        """Asks for one event type of the whole organization, which only an owner's or an admin's token may."""
        _page(self._get("/event_types", {"organization": uri(organization, "organizations"), "count": 1}))

    def can_read_events(self, organization):
        """Asks for one meeting of the whole organization."""
        _page(self._get("/scheduled_events", {"organization": uri(organization, "organizations"), "count": 1}))

    def can_read_user_events(self, user):
        _page(self._get("/scheduled_events", {"user": uri(user, "users"), "count": 1}))

    def event_types(self, organization):
        """Every event type of the organization, deleted ones too: `{uri, name, owner, kind, active, deleted}`.

        A row whose URI is not one of Calendly's is left out, not followed."""
        params = {"organization": uri(organization, "organizations"), "count": PAGE}
        found = {}
        for row in self._rows("/event_types", params, MOST_PAGES):
            try:
                found.setdefault(uri(row.get("uri"), "event_types"), row)
            except CalendlyError:
                continue
        return [_event_type(address, row) for address, row in found.items()]

    def scheduled_events(self, organization, starts_from, starts_before):
        """The active meetings of the organization that start in the window, by start time. Each is
        `{uri, name, event_type, starts_at, ends_at, updated_at, place_kind, place, join_url, join_state, hosts,
        guests, people}`: `hosts` are `{name, email}`, `guests` addresses, `people` the number of active invitees.

        A row whose URIs or times are not Calendly's is left out, not followed."""
        return self._events({"organization": uri(organization, "organizations")}, starts_from, starts_before)

    def user_events(self, user, starts_from, starts_before):
        """Use the token owner's own events, including bookings with no reusable event type."""
        return self._events({"user": uri(user, "users")}, starts_from, starts_before)

    def _events(self, scope, starts_from, starts_before):
        params = {
            **scope,
            "status": "active",
            "min_start_time": _iso(starts_from),
            "max_start_time": _iso(starts_before),
            "sort": "start_time:asc",
            "count": PAGE,
        }
        found = {}
        for row in self._rows("/scheduled_events", params, MOST_EVENT_PAGES):
            if row.get("status") != "active":
                continue
            if event := _event(row, personal="user" in scope):
                found.setdefault(event["uri"], event)
        return list(found.values())

    def _rows(self, path, params, limit):
        """Only send continuation tokens to the original endpoint. A truncated list is not a complete read."""
        seen = set()
        for _ in range(limit):
            rows, token = _page(self._get(path, params))
            yield from rows
            if not token:
                return
            if token in seen:
                break
            seen.add(token)
            params = {**params, "page_token": token}
        raise CalendlyError("no_answer")

    def _invitees(self, event):
        path = uri(event, "scheduled_events").removeprefix(HOST)
        return self._rows(f"{path}/invitees", {"count": PAGE}, MOST_PAGES)

    def no_show_counts(self, event):
        """Include everyone, even when the meeting is too large to keep every name."""
        marked = active = 0
        for row in self._invitees(event):
            if row.get("status") == "active":
                active += 1
                marked += isinstance(row.get("no_show"), dict)
        return marked, active

    def invitees(self, event):
        """Up to MOST_PEOPLE active invitees: `[{name, email, answers, no_show}]`, where `answers` is
        `[{question, answer}]` and `no_show` says whether the host marked them as a no-show. Their links, numbers and
        tracking are not read."""
        found = []
        for row in self._invitees(event):
            if row.get("status") != "active":
                continue
            answers = row.get("questions_and_answers")
            answers = [
                {"question": _text(each.get("question"), 300), "answer": _text(each.get("answer"), 1000)}
                for each in (answers if isinstance(answers, list) else [])[:MOST_PEOPLE]
                if isinstance(each, dict)
            ]
            found.append(
                {
                    "name": _text(row.get("name")),
                    "email": _email(row.get("email")),
                    "answers": [each for each in answers if each["question"] and each["answer"]],
                    "no_show": isinstance(row.get("no_show"), dict),
                }
            )
            if len(found) == MOST_PEOPLE:
                break
        return found

    def event(self, address, *, personal=False):
        """One meeting as `scheduled_events` gives it, with `active` and its `cancellation`: `{by, reason, at}`, where
        `by` is `host` or `invitee` and never a name. None when the answer is not a meeting that can be kept."""
        resource = self._get(uri(address, "scheduled_events").removeprefix(HOST)).get("resource")
        found = _event(resource, personal=personal) if isinstance(resource, dict) else None
        if not found:
            return None
        if found["uri"] != address or resource.get("status") not in ("active", "canceled"):
            raise CalendlyError("no_answer")
        cancellation = resource.get("cancellation") if isinstance(resource.get("cancellation"), dict) else {}
        by = cancellation.get("canceler_type")
        return found | {
            "active": resource.get("status") == "active",
            "cancellation": {
                "by": by if by in CANCELLERS else "",
                "reason": _text(cancellation.get("reason"), 1000),
                "at": _moment(cancellation.get("created_at")),
            },
        }

    def moved_to(self, address):
        """The meeting that an invitee of this one was rescheduled to, or None when nobody was. Calendly cancels the
        old meeting and makes a new one; the invitee's `new_invitee` names it."""
        for row in self._invitees(address):
            new = row.get("new_invitee")
            if row.get("rescheduled") is True and isinstance(new, str) and (found := _NEW_INVITEE.fullmatch(new)):
                return found.group(1)
        return None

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
        proxy=os.environ.get("PZ_OUTBOUND_PROXY") or None,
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
    if not isinstance(rows, list) or (pagination is not None and not isinstance(pagination, dict)):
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


def _event(row, *, personal=False):
    """A meeting as `scheduled_events` gives it, or None when it is not one that can be kept."""
    try:
        address = uri(row.get("uri"), "scheduled_events")
        event_type = "" if personal and not row.get("event_type") else uri(row.get("event_type"), "event_types")
    except CalendlyError:
        return None
    starts_at, ends_at = _moment(row.get("start_time")), _moment(row.get("end_time"))
    if not starts_at or not ends_at or ends_at <= starts_at:
        return None
    counter = row.get("invitees_counter") if isinstance(row.get("invitees_counter"), dict) else {}
    people = counter.get("active")
    return {
        "uri": address,
        "name": _text(row.get("name")),
        "event_type": event_type,
        "starts_at": starts_at,
        "ends_at": ends_at,
        "updated_at": _moment(row.get("updated_at")),
        **_place(row.get("location")),
        "hosts": [
            {
                "name": _text(each.get("user_name")),
                "email": _email(each.get("user_email")),
                "uri": each["user"] if isinstance(each.get("user"), str) else "",
            }
            for each in _rows(row.get("event_memberships"))
        ],
        "guests": [email for each in _rows(row.get("event_guests")) if (email := _email(each.get("email")))],
        "people": people if isinstance(people, int) and people >= 0 else 0,
    }


def _place(location):
    """`{place_kind, place, join_url, join_state}` of a location. A link is checked where it is kept."""
    location = location if isinstance(location, dict) else {}
    kind = location.get("type")
    found = {"place_kind": "", "place": "", "join_url": "", "join_state": ""}
    if kind in CONFERENCES:
        link = location.get("join_url") if isinstance(location.get("join_url"), str) else ""
        failed = location.get("status") == "failed"
        state = "failed" if failed else ("" if link else "pending")
        safe_link = link.strip() if not failed and link.strip().lower().startswith("https://") else ""
        return found | {"place_kind": "online", "join_url": safe_link[:2000], "join_state": state}
    if kind in CALLS:
        return found | {"place_kind": "phone"}
    if kind == "physical":
        return found | {"place_kind": "physical", "place": _text(location.get("location"), 300)}
    if kind:
        place = _text(location.get("location"), 300) if kind == "custom" else ""
        return found | {"place_kind": "other", "place": place}
    return found


def _rows(value):
    return [each for each in value[:MOST_PEOPLE] if isinstance(each, dict)] if isinstance(value, list) else []


def _moment(value):
    """A time with its zone, or None."""
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def _iso(moment):
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _email(value):
    """An address as Calendly gives it, or "". Whether it is one is checked where it is kept."""
    return value.strip()[:254] if isinstance(value, str) and "@" in value else ""


def _text(value, longest=200):
    """One line of printable text."""
    if not isinstance(value, str):
        return ""
    return " ".join("".join(each for each in value if each.isprintable() or each.isspace()).split())[:longest]
