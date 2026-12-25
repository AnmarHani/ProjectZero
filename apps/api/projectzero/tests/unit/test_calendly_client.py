# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Offline checks for Calendly pagination and validation."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from projectzero.items.calendly import client

pytestmark = [pytest.mark.unit, pytest.mark.feature("meetings")]

NOW = datetime(2026, 12, 21, tzinfo=UTC)
HOST = client.HOST
USER = f"{HOST}/users/User"
ORG = f"{HOST}/organizations/Org"
EVENTS = f"{HOST}/scheduled_events"


def scheduled(number):
    return {
        "uri": f"{EVENTS}/{number}",
        "event_type": f"{HOST}/event_types/Intro",
        "status": "active",
        "start_time": NOW.isoformat(),
        "end_time": (NOW + timedelta(hours=1)).isoformat(),
    }


def page(rows, token=None):
    return httpx.Response(
        200,
        json={"collection": rows, "pagination": {"next_page_token": token, "next_page": "https://elsewhere.example/"}},
    )


def mock(monkeypatch, reply):
    monkeypatch.setattr(client, "transport", httpx.MockTransport(reply))
    monkeypatch.delenv("PZ_OUTBOUND_PROXY", raising=False)
    return client.open("test-token")


@pytest.mark.parametrize("personal", [True, False])
def test_event_pages_use_the_original_scope_and_host(monkeypatch, personal):
    seen = []

    def reply(request):
        assert request.url.host == "api.calendly.com" and request.url.path == "/scheduled_events"
        assert request.url.params["user" if personal else "organization"] == (USER if personal else ORG)
        assert request.url.params["count"] == "100"
        seen.append(request.url.params.get("page_token"))
        start = (len(seen) - 1) * 100
        return page(
            [scheduled(i) for i in range(start, min(start + 100, 250))], f"page-{len(seen)}" if start < 200 else None
        )

    with mock(monkeypatch, reply) as api:
        end = NOW + timedelta(days=1)
        rows = api.user_events(USER, NOW, end) if personal else api.scheduled_events(ORG, NOW, end)
    assert seen == [None, "page-1", "page-2"]
    assert [row["uri"] for row in rows] == [f"{EVENTS}/{i}" for i in range(250)]


@pytest.mark.parametrize("tokens", [["loop", "loop"], ["one", "two"]])
def test_unfinished_lists_do_not_look_like_a_successful_partial_read(monkeypatch, tokens):
    monkeypatch.setattr(client, "MOST_PAGES", 2 if tokens[0] == "one" else 12)
    answers = iter(tokens)
    with mock(monkeypatch, lambda _: page([{"uri": f"{HOST}/event_types/Intro"}], next(answers))) as api:
        with pytest.raises(client.CalendlyError, match="no_answer"):
            api.event_types(ORG)


def test_find_people_and_moves_beyond_the_first_page_without_storing_private_fields(monkeypatch):
    def reply(request):
        assert request.url.path == "/scheduled_events/A/invitees"
        if "page_token" not in request.url.params:
            return page([{"status": "canceled"}], "more")
        assert request.url.params["page_token"] == "more"
        return page(
            [
                {
                    "status": "active",
                    "name": "Person",
                    "email": "person@example.org",
                    "payment": "private",
                    "tracking": "private",
                    "text_reminder_number": "private",
                    "cancel_url": "private",
                    "reschedule_url": "private",
                    "no_show": {"marked_by": "private"},
                },
                {"status": "canceled", "rescheduled": True, "new_invitee": f"{EVENTS}/B/invitees/C"},
            ]
        )

    with mock(monkeypatch, reply) as api:
        assert api.invitees(f"{EVENTS}/A") == [
            {"name": "Person", "email": "person@example.org", "answers": [], "no_show": True}
        ]
        assert api.moved_to(f"{EVENTS}/A") == f"{EVENTS}/B"


def test_count_no_shows_beyond_the_display_limit(monkeypatch):
    def reply(request):
        if "page_token" not in request.url.params:
            return page([{"status": "active", "no_show": {}}] * client.MOST_PEOPLE, "more")
        return page([{"status": "active"}, {"status": "canceled", "no_show": {}}])

    with mock(monkeypatch, reply) as api:
        assert len(api.invitees(f"{EVENTS}/A")) == client.MOST_PEOPLE
        assert api.no_show_counts(f"{EVENTS}/A") == (client.MOST_PEOPLE, client.MOST_PEOPLE + 1)


@pytest.mark.parametrize("resource", [scheduled("B"), scheduled("A") | {"status": "unknown"}])
def test_wrong_booking_or_unknown_status_cannot_cancel_a_meeting(monkeypatch, resource):
    with mock(monkeypatch, lambda _: httpx.Response(200, json={"resource": resource})) as api:
        with pytest.raises(client.CalendlyError, match="no_answer"):
            api.event(f"{EVENTS}/A")


@pytest.mark.parametrize("kind", [*client.CALLS, *client.CONFERENCES, "ask_invitee"])
def test_phone_numbers_and_insecure_links_are_never_imported(monkeypatch, kind):
    event = scheduled("A") | {
        "location": {"type": kind, "location": "+123456", "join_url": "http://elsewhere.example/"}
    }
    with mock(monkeypatch, lambda _: httpx.Response(200, json={"resource": event})) as api:
        kept = api.event(f"{EVENTS}/A")
        assert not kept["join_url"] and not kept["place"]
        if kind in client.CONFERENCES:
            assert kept["place_kind"] == "online"


@pytest.mark.parametrize(
    "call",
    [
        lambda api: api.can_read_user_events(USER),
        lambda api: api.can_read_events(ORG),
        lambda api: api.can_read_event_types(ORG),
        lambda api: api.me(),
    ],
)
def test_an_invalid_success_reply_cannot_connect_a_calendar(monkeypatch, call):
    with mock(monkeypatch, lambda _: httpx.Response(200, json={"resource": ["bad"]})) as api:
        with pytest.raises(client.CalendlyError, match="no_answer"):
            call(api)


@pytest.mark.parametrize("bad", [False, [], "bad", {"next_page_token": "https://elsewhere.example"}])
def test_a_malformed_continuation_is_never_treated_as_the_final_page(monkeypatch, bad):
    with mock(monkeypatch, lambda _: httpx.Response(200, json={"collection": [], "pagination": bad})) as api:
        with pytest.raises(client.CalendlyError, match="no_answer"):
            api.event_types(ORG)
