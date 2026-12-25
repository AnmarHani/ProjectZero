# SPDX-License-Identifier: AGPL-3.0-only

import json
import logging

import httpx
import pytest
from django.test import Client

from projectzero.core import i18n, secrets
from projectzero.core.audit_models import AuditEntry
from projectzero.items.calendly import client, connection
from projectzero.tests.give import ORG, give
from plane.license.models import InstanceConfiguration

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

PAGE = "/api/pz/settings/meetings/"
CALENDLY, TEST = f"{PAGE}calendly/", f"{PAGE}calendly/test/"
JSON = {"content_type": "application/json"}
HOST = "https://api.calendly.com"
ORGANIZATION = f"{HOST}/organizations/AAAA1111"
OTHER_ORGANIZATION = f"{HOST}/organizations/ZZZZ9999"
TOKEN = "MARKER.TOKEN-1"


class FakeCalendly:
    """Answers the three calls of a check as an admin's token of `organization` would. A test changes `answers`."""

    def __init__(self):
        self.organization = ORGANIZATION
        self.requests = []
        self.answers = {}

    def __call__(self, request):
        self.requests.append(request)
        path = request.url.path
        if path in self.answers:
            answer = self.answers[path]
            return answer(request) if callable(answer) else answer
        if path == "/users/me":
            resource = {
                "uri": f"{HOST}/users/BBBB2222",
                "name": "Huda in Calendly",
                "current_organization": self.organization,
                "email": "huda@calendly.example",
            }
            return httpx.Response(200, json={"resource": resource})
        if path in ("/event_types", "/scheduled_events"):
            return httpx.Response(200, json={"collection": [], "pagination": {"next_page_token": None}})
        return httpx.Response(404, json={"title": "Resource Not Found"})

    def paths(self):
        return [request.url.path for request in self.requests if isinstance(request, httpx.Request)]


@pytest.fixture
def calendly(monkeypatch):
    fake = FakeCalendly()
    monkeypatch.setattr(client, "transport", httpx.MockTransport(fake))
    monkeypatch.setattr(client.time, "sleep", lambda seconds: fake.requests.append(("slept", seconds)))
    return fake


@pytest.fixture
def admin(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def call(admin):
    browser = Client()
    browser.force_login(admin)

    def run(method, url, body=None):
        return browser.generic(method, url, json.dumps(body) if body is not None else "", **JSON)

    return run


def text(key, **params):
    return i18n.t(f"calendly.{key}", "en", **params)


def test_only_who_manages_meetings_opens_the_page(workspace, make_user, admin, calendly):
    browser = Client()
    browser.force_login(make_user("sara@example.com"))
    for method, url in (("GET", PAGE), ("PUT", CALENDLY), ("DELETE", CALENDLY), ("POST", TEST)):
        assert browser.generic(method, url, json.dumps({"token": TOKEN}), **JSON).status_code == 403, (method, url)
    assert calendly.requests == []


def test_nothing_is_connected_at_first(call):
    assert call("GET", PAGE).json() == {
        "calendly": {
            "state": "off",
            "account": "",
            "connected_at": None,
            "token_set": False,
            "status": {},
            "following": 0,
        },
        "window_days": 60,
        "interval_minutes": 15,
    }


@pytest.mark.feature("meetings")
def test_connecting_checks_the_token_and_never_shows_it(call, calendly, caplog):
    caplog.set_level(logging.DEBUG)
    answer = call("PUT", CALENDLY, {"token": f" {TOKEN} "})

    assert answer.status_code == 200
    shown = answer.json()["calendly"]
    assert (shown["state"], shown["account"], shown["token_set"]) == ("ok", "Huda in Calendly", True)
    assert shown["connected_at"]
    assert TOKEN not in answer.content.decode() + call("GET", PAGE).content.decode()

    # The three checks, each with the token and nothing of ours.
    assert calendly.paths() == ["/users/me", "/event_types", "/scheduled_events"]
    for request in calendly.requests:
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        assert request.url.host == "api.calendly.com" and request.url.scheme == "https"
        assert set(request.url.params) <= {"organization", "count"}
    assert calendly.requests[1].url.params["organization"] == ORGANIZATION

    row = InstanceConfiguration.objects.get(key=connection.TOKEN)
    assert row.is_encrypted and TOKEN not in row.value
    assert secrets.get_value(connection.TOKEN) == TOKEN
    assert secrets.get_value(connection.ORGANIZATION) == ORGANIZATION

    entry = AuditEntry.objects.get(action="calendly.connected")
    assert (entry.before, entry.after) == (None, {"calendly_organization": ORGANIZATION})
    assert TOKEN not in caplog.text and "Huda in Calendly" not in str(entry.after)


def refused_scope(request):
    body = {"title": "Insufficient Scope", "required_scopes": ["scheduled_events:read", "<b>not a scope</b>"]}
    return httpx.Response(403, json=body)


def unreachable(request):
    raise httpx.ConnectError("no route", request=request)


@pytest.mark.feature("meetings")
@pytest.mark.parametrize(
    ("path", "answer", "problem", "explained"),
    [
        ("/users/me", httpx.Response(401, json={"title": "Unauthenticated"}), "token_refused", text("token_refused")),
        (
            "/scheduled_events",
            refused_scope,
            "scope_missing",
            text("scope_missing", scopes="scheduled_events:read"),
        ),
        (
            "/event_types",
            httpx.Response(403, json={"title": "Insufficient Scope"}),
            "scope_missing",
            text("scope_missing_unnamed", scopes="users:read, event_types:read, scheduled_events:read"),
        ),
        ("/event_types", httpx.Response(403, json={"title": "Permission Denied"}), "not_org_admin", None),
        ("/users/me", unreachable, "unreachable", text("unreachable")),
        ("/users/me", httpx.Response(500, text="<html>"), "no_answer", text("no_answer")),
        ("/users/me", httpx.Response(200, text="not json"), "no_answer", text("no_answer")),
        ("/users/me", httpx.Response(302, headers={"Location": "https://elsewhere.example/"}), "no_answer", None),
    ],
)
def test_each_refusal_says_what_is_wrong(call, calendly, path, answer, problem, explained):
    calendly.answers[path] = answer
    refused = call("PUT", CALENDLY, {"token": TOKEN})

    assert refused.status_code == 422
    body = refused.json()
    assert (body["code"], body["details"]["problem"]) == ("calendly_check_failed", problem)
    assert body["message"] == (explained or text(problem))
    if problem == "scope_missing":
        assert "<b>" not in body["details"]["scopes"]
    assert not secrets.is_set(connection.TOKEN)
    assert not AuditEntry.objects.filter(action="calendly.connected").exists()
    assert "elsewhere.example" not in {request.url.host for request in calendly.requests}


@pytest.mark.parametrize(
    "resource",
    [
        {"uri": "https://evil.example/users/B", "current_organization": ORGANIZATION},
        {"uri": f"{HOST}/users/B", "current_organization": "https://evil.example/organizations/A"},
        {"uri": f"{HOST}/users/B", "current_organization": f"{HOST}/organizations/A?x=1"},
        {"uri": f"{HOST}/users/B"},
    ],
)
def test_an_address_in_an_answer_is_used_only_when_it_is_calendlys(call, calendly, resource):
    calendly.answers["/users/me"] = httpx.Response(200, json={"resource": resource})
    assert call("PUT", CALENDLY, {"token": TOKEN}).json()["details"]["problem"] == "no_answer"
    assert calendly.paths() == ["/users/me"]


def test_an_answer_too_large_is_refused(call, calendly):
    calendly.answers["/users/me"] = httpx.Response(200, content=b"[" + b"0," * client.LARGEST_ANSWER + b"0]")
    assert call("PUT", CALENDLY, {"token": TOKEN}).json()["details"]["problem"] == "no_answer"


def test_a_token_is_made_of_what_tokens_are_made_of(call, calendly):
    for token in ("", "two words", "line\nbreak", "x" * 4001):
        assert call("PUT", CALENDLY, {"token": token}).status_code == 422, token
    assert calendly.requests == []


@pytest.mark.feature("meetings")
def test_calendly_says_how_long_to_wait(call, calendly):
    first = []

    def me(request):
        if first:
            return FakeCalendly()(request)
        first.append(request)
        return httpx.Response(429, headers={"X-RateLimit-Reset": "5"})

    calendly.answers["/users/me"] = me
    calendly.answers["/event_types"] = httpx.Response(
        200, json={"collection": []}, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "500"}
    )

    assert call("PUT", CALENDLY, {"token": TOKEN}).status_code == 200
    slept = [entry[1] for entry in calendly.requests if isinstance(entry, tuple)]
    assert slept == [5, client.LONGEST_WAIT]


def test_calendly_that_never_lets_us_in_is_no_answer(call, calendly):
    calendly.answers["/users/me"] = httpx.Response(429, headers={"X-RateLimit-Reset": "2"})
    assert call("PUT", CALENDLY, {"token": TOKEN}).json()["details"]["problem"] == "no_answer"
    assert calendly.paths().count("/users/me") == 3


def test_another_organization_is_refused_until_the_first_is_disconnected(call, calendly):
    call("PUT", CALENDLY, {"token": TOKEN})
    calendly.organization = OTHER_ORGANIZATION

    refused = call("PUT", CALENDLY, {"token": "another-token"})
    assert (refused.status_code, refused.json()["code"]) == (409, "other_organization")
    assert refused.json()["message"] == text("other_organization")
    assert secrets.get_value(connection.TOKEN) == TOKEN

    assert call("DELETE", CALENDLY).status_code == 204
    assert call("PUT", CALENDLY, {"token": "another-token"}).json()["calendly"]["state"] == "ok"
    assert secrets.get_value(connection.ORGANIZATION) == OTHER_ORGANIZATION


@pytest.mark.feature("meetings")
def test_a_new_token_of_the_same_organization_replaces_the_old_one(call, calendly):
    first = call("PUT", CALENDLY, {"token": TOKEN}).json()["calendly"]
    refused = {"state": "refused", "told": True, "last_ok_at": "2026-12-01T10:00Z"}
    secrets.write({connection.STATUS: json.dumps(refused)})
    assert call("GET", PAGE).json()["calendly"]["state"] == "refused"

    again = call("PUT", CALENDLY, {"token": "the-new-token"}).json()["calendly"]
    assert again["connected_at"] == first["connected_at"]
    assert (again["state"], again["status"]) == ("ok", {"last_ok_at": "2026-12-01T10:00Z"})
    assert secrets.get_value(connection.TOKEN) == "the-new-token"
    entry = AuditEntry.objects.filter(action="calendly.connected").latest("at")
    assert entry.before == entry.after == {"calendly_organization": ORGANIZATION}


@pytest.mark.feature("meetings")
def test_disconnecting_deletes_the_token_and_the_other_keys(call, calendly):
    call("PUT", CALENDLY, {"token": TOKEN})
    assert call("DELETE", CALENDLY).status_code == 204

    assert call("GET", PAGE).json()["calendly"]["state"] == "off"
    keys = (connection.TOKEN, connection.ORGANIZATION, connection.ACCOUNT, connection.CONNECTED_AT, connection.STATUS)
    for key in keys:
        assert not secrets.is_set(key), key
    entry = AuditEntry.objects.get(action="calendly.disconnected")
    assert (entry.before, entry.after) == ({"calendly_organization": ORGANIZATION}, None)

    # Nothing left to disconnect, so nothing is recorded.
    assert call("DELETE", CALENDLY).status_code == 204
    assert AuditEntry.objects.filter(action="calendly.disconnected").count() == 1


@pytest.mark.feature("meetings")
def test_the_saved_token_is_tested_again_on_request(call, calendly):
    assert call("POST", TEST).json()["problem"] == "not_connected"
    assert calendly.requests == []

    call("PUT", CALENDLY, {"token": TOKEN})
    passed = call("POST", TEST).json()
    assert (passed["ok"], passed["account"], passed["problem"]) == (True, "Huda in Calendly", None)
    assert passed["explanation"] == text("test_passed", name="Huda in Calendly") and passed["at"]

    calendly.answers["/event_types"] = httpx.Response(403, json={"title": "Permission Denied"})
    failed = call("POST", TEST).json()
    assert (failed["ok"], failed["problem"], failed["explanation"]) == (False, "not_org_admin", text("not_org_admin"))

    del calendly.answers["/event_types"]
    calendly.organization = OTHER_ORGANIZATION
    assert call("POST", TEST).json()["problem"] == "other_organization"

    # A test changes nothing.
    assert call("GET", PAGE).json()["calendly"]["state"] == "ok"
    assert AuditEntry.objects.filter(action__startswith="calendly.").count() == 1


def test_a_token_that_can_no_longer_be_read_says_so(call, calendly):
    call("PUT", CALENDLY, {"token": TOKEN})
    InstanceConfiguration.objects.filter(key=connection.TOKEN).update(value="not what was encrypted")

    assert call("GET", PAGE).json()["calendly"]["state"] == "unreadable"
    tested = call("POST", TEST).json()
    assert (tested["problem"], tested["explanation"]) == ("unreadable", text("unreadable"))
    assert calendly.paths() == ["/users/me", "/event_types", "/scheduled_events"]


def test_the_page_shows_what_the_reading_found_but_not_whom_it_told(call, calendly):
    call("PUT", CALENDLY, {"token": TOKEN})
    status = {"state": "failing", "failing_since": "2026-12-18T08:00Z", "problem": "unreachable", "told": True}
    secrets.write({connection.STATUS: json.dumps(status)})

    shown = call("GET", PAGE).json()["calendly"]
    assert shown["state"] == "failing"
    assert shown["status"] == {key: value for key, value in status.items() if key != "told"}


def test_the_connection_never_follows_a_redirect_or_the_environment():
    with client.open(TOKEN) as calendly:
        assert calendly._http.follow_redirects is False
        assert calendly._http.trust_env is False
        assert str(calendly._http.base_url).rstrip("/") == HOST
