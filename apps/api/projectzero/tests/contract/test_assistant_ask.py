# SPDX-License-Identifier: AGPL-3.0-only

import json
import logging
import uuid
from contextlib import aclosing

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from projectzero.ai import check, client, limits, prompts
from projectzero.ai.assistant import ask as door
from projectzero.ai.assistant import help
from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.permissions import ORG_AUDIT_READ
from projectzero.tests.ai import call, left_by, put
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]

URL = "/api/pz/ai/assistant/ask"
HOW_TO = "How do I send a request? MARKER-SENTENCE"
WORDS_A_SECOND = {"slow": 0.5, "usable": 3, "fast": 20}


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com", first_name="Sara", last_name="Haddad")


@pytest.fixture(autouse=True)
def empty_line(monkeypatch):
    monkeypatch.setattr(limits, "ASK_AGAIN_SECONDS", 0.05)
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)


@pytest.fixture
def ask(fake_ai, sara):
    """`ask("How do I …", speed="fast", write=True)`: the events of Sara's call, or the response when it is refused."""

    def run(text=HOW_TO, *, model="help_answer", speed="slow", on="1", when=lambda event: None, **body):
        report = {"address": fake_ai.url, "model": model, "schema_ok": True}
        report |= check.speed(1, 10, 10 / WORDS_A_SECOND[speed])
        put(LLM_ENABLED=on, LLM_BASE_URL=fake_ai.url, LLM_MODEL=model, LLM_LAST_TEST=json.dumps(report))
        response, events = call(sara, URL, {"text": text, **body}, when=when)
        return response if events is None else events

    return run


@pytest.fixture
def kind(monkeypatch):
    """`kind("do")(fn)` registers a kind for one test."""
    return lambda name: lambda fn: monkeypatch.setitem(door.HANDLERS, name, fn)


def names(events):
    return [name for name, _ in events]


def text_of(events):
    return "".join(data["text"] for name, data in events if name == "delta")


# How-to questions


@pytest.mark.feature("assistant")
@pytest.mark.feature("assistant")
def test_a_slow_server_is_not_asked_how_to_do_something(ask, fake_ai, sara):
    kind, text, done = ask()
    assert kind == ("kind", {"kind": "help", "others": ["find", "do"]})
    assert text[0] == "help" and text[1]["key"] == "send-a-request"
    assert [other["key"] for other in text[1]["more"]] == ["send-for-somebody-else", "send-requests-automatically"]
    assert text[1]["page"] == f"/northwind/profile/{sara.id}/requests"
    assert done == ("done", {"seconds": 0, "steps": 0})
    assert fake_ai.requests == []
    assert limits.left_this_hour(sara.id) == 30


@pytest.mark.parametrize("options", [{"speed": "fast"}, {"write": True}, {"speed": "usable", "write": True}])
def test_the_model_shortens_the_help_text(ask, fake_ai, sara, options):
    events = ask(**options)
    assert names(events) == ["kind", "help", *["delta"] * (len(events) - 3), "done"]
    assert text_of(events) == "Open Your work. See ", "no HTML and no link of its own"
    assert limits.left_this_hour(sara.id) == 29
    assert limits._valkey().zcard(limits.RUNNING) == 0

    text, _ = help.find(HOW_TO, "en", sara)
    assert fake_ai.requests == [
        {
            "model": "help_answer",
            "messages": [
                {"role": "system", "content": prompts.HELP["en"]},
                {"role": "user", "content": f"{text.title}\n{text.body}\n---\n{HOW_TO}"},
            ],
            "max_tokens": door.HELP_ANSWER_TOKENS,
            "stream": True,
            "chat_template_kwargs": {"enable_thinking": False},
        }
    ]
    sent = json.dumps([fake_ai.requests, fake_ai.headers]).lower()
    for private in ("sara", "haddad", "example.com", str(sara.id), sara.id.hex):
        assert private not in sent


@pytest.mark.feature("assistant")
def test_whoever_does_not_run_it_learns_who_does(ask, fake_ai, sara):
    question = "Where is the audit log?"
    told = ask(question, speed="fast")[1][1]
    assert (told["key"], told["title"], told["page"]) == (None, help._texts("en")["audit-log"].title, None)
    assert told["body"] == i18n.t("help.for_admins", "en") and "audit-log" not in [one["key"] for one in told["more"]]
    assert not fake_ai.requests, "the steps are not there for them, also not for the model"
    give(sara, [ORG_AUDIT_READ], ORG)
    assert ask(question)[1][1]["key"] == "audit-log"


@pytest.mark.parametrize("options", [{"speed": "fast"}, {"write": True}, {"mode": "help", "speed": "fast"}])
def test_the_model_is_not_asked_without_a_help_text(ask, fake_ai, options):
    events = ask("How do I bake bread?", **options)
    assert events[1:] == [("help", {}), ("done", {"seconds": 0, "steps": 0})]
    assert fake_ai.requests == []


def test_the_help_text_stays_when_the_server_fails(ask):
    events = ask(model="refuse", write=True)
    message = i18n.t("ai.assistant_ai_no_answer", "en")
    assert names(events) == ["kind", "help", "error"]
    assert events[-1][1] == {"code": "ai_no_answer", "message": message}


def test_what_was_written_stays_when_time_runs_out(ask, monkeypatch):
    monkeypatch.setattr(client, "TOTAL_SECONDS", 1)
    events = ask(model="stall", write=True)
    assert text_of(events) == "One word"
    assert events[-1][0] == "error" and events[-1][1]["code"] == "cut_short"


# The other kinds


def test_a_kind_that_nobody_has_built(ask, fake_ai, monkeypatch):
    monkeypatch.setattr(door, "HANDLERS", {})
    events = ask("Turn my stickies into tasks")
    assert events == [
        ("kind", {"kind": "do", "others": ["help", "find"]}),
        ("error", {"code": "cannot_do_this", "message": i18n.t("ai.cannot_do_this", "en")}),
    ]
    assert names(ask("what is overdue?", mode="summary")) == ["kind", "error"]
    assert fake_ai.requests == []


def test_a_kind_answers_with_its_own_events(ask, fake_ai, sara, kind):
    project, seen = str(uuid.uuid4()), []

    @kind("do")
    async def do(request, body, emit):
        seen.append((request.user.id, body))
        answer = door.model(
            request.user, emit, [{"role": "user", "content": "x"}], max_tokens=5, schema={"type": "object"}
        )
        async with aclosing(answer):
            async for waiting, piece in answer:
                yield waiting or emit("step", {"text": piece})

    body = {"where": {"project": project, "items": [project]}, "lines": [{"n": 1, "kind": "sticky", "id": project}]}
    events = ask("Turn my stickies into tasks", model="plain", plan=["signed"], **body)
    assert names(events) == ["kind", "step", "step", "step", "done"]
    assert events[-1][1]["steps"] == 3
    [(person, given)] = seen
    assert person == sara.id
    assert given == {
        "text": "Turn my stickies into tasks",
        "mode": None,
        "where": {
            "project": uuid.UUID(project),
            "item": None,
            "cycle": None,
            "module": None,
            "items": [uuid.UUID(project)],
        },
        "lines": [{"n": 1, "kind": "sticky", "id": uuid.UUID(project)}],
        "plan": ["signed"],
        "write": False,
    }
    [sent] = fake_ai.requests
    assert sent["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "answer", "schema": {"type": "object"}},
    }
    assert sent["chat_template_kwargs"] == {"enable_thinking": False}
    assert limits.left_this_hour(sara.id) == 29


def test_a_kind_can_refuse_before_and_during_the_answer(ask, kind):
    @kind("do")
    def before(request, body, emit):
        raise NotFound()

    assert ask("Turn my stickies into tasks").status_code == 404

    @kind("do")
    async def during(request, body, emit):
        yield emit("read", {})
        raise NotFound()

    events = ask("Turn my stickies into tasks")
    assert names(events) == ["kind", "read", "error"] and events[-1][1]["code"] == "not_found"


# Waiting and leaving


@pytest.mark.feature("assistant")
@pytest.mark.feature("assistant")
def test_a_second_question_waits_for_the_first(ask, sara):
    assert limits.acquire(sara.id, 1) == 0
    events = ask(write=True, when=lambda event: event[0] == "waiting" and limits.release(sara.id))
    assert names(events)[:3] == ["kind", "help", "waiting"]
    assert events[2][1] == {"position": 1} and events[-1][0] == "done"


def test_stopping_stops_the_ai_server(ask, fake_ai):
    events = ask(model="slow", write=True, when=lambda event: event[0] == "delta" and "leave")
    assert names(events)[:3] == ["kind", "help", "delta"]
    assert left_by(fake_ai) == ["slow"]
    assert limits._valkey().zcard(limits.RUNNING) == 0


# Refusals


@pytest.mark.feature("assistant")
def test_off(ask, fake_ai):
    response = ask(on="0", write=True)
    assert (response.status_code, response.json()["code"]) == (409, "ai_off")
    assert fake_ai.requests == []


@pytest.mark.feature("assistant")
def test_the_hourly_limit(ask, fake_ai, kind):
    put(LLM_PER_PERSON_HOURLY="1")
    assert ask(write=True)[-1][0] == "done"

    @kind("do")
    def do(request, body, emit):
        raise AssertionError

    for refused in (ask(write=True), ask("Turn my stickies into tasks")):
        assert (refused.status_code, refused.json()["code"]) == (429, "ai_limit_reached")
        assert refused.json()["details"]["minutes"] == 60
    assert names(ask(speed="fast")) == ["kind", "help", "done"], "the help text costs nothing"
    assert len(fake_ai.requests) == 1


@pytest.mark.feature("assistant")
def test_the_limits_of_the_organization_and_of_nobody(ask, fake_ai):
    limits._valkey().delete(limits.ORGANIZATION)
    put(LLM_PER_PERSON_HOURLY="0", LLM_ORG_DAILY="0")
    assert names(ask(speed="fast")).count("done") == 1 and len(fake_ai.requests) == 1, "unlimited is not nothing left"
    put(LLM_ORG_DAILY="1")
    refused = ask(write=True)
    assert (refused.status_code, refused.json()["code"]) == (429, "ai_organization_limit_reached")
    assert "24" in refused.json()["message"] and len(fake_ai.requests) == 1


@pytest.mark.parametrize(
    "body, unknown",
    [({"title": "x"}, "title"), ({"where": {"name": "x"}}, "name"), ({"lines": [{"n": 1, "text": "x"}]}, "text")],
)
def test_a_key_that_has_no_business_here(ask, fake_ai, body, unknown):
    response = ask(write=True, **body)
    assert (response.status_code, response.json()["code"]) == (400, "invalid")
    assert response.json()["details"] == {"fields": {unknown: "unknown"}}
    assert fake_ai.requests == []


@pytest.mark.parametrize(
    "body", [{"text": " "}, {"mode": "delete"}, {"where": {"project": "x"}}, {"lines": [{"n": 1}]}]
)
def test_a_value_that_cannot_be_read(ask, body):
    response = ask(**body)
    assert (response.status_code, response.json()["code"]) == (422, "invalid")


def test_a_first_line_without_an_end(ask, fake_ai):
    """Long notes stand below the first line. The words that decide what is meant are searched in that line only."""
    put(LLM_CONTEXT_TOKENS="128000")
    response = ask("move item" + " to" * 30_000)
    assert (response.status_code, response.json()["code"]) == (422, "text_too_long")
    assert fake_ai.requests == []


def test_a_text_that_does_not_fit(ask, fake_ai):
    response = ask("word " * 1000)
    assert (response.status_code, response.json()["code"]) == (422, "text_too_long")
    details = response.json()["details"]
    assert details == {"used": 1000, "limit": 736, "unit": "words"}
    assert "1000 words" in response.json()["message"] and "736" in response.json()["message"]
    assert names(ask("word " * details["limit"], mode="help")) == ["kind", "help", "done"]
    assert fake_ai.requests == []


def test_only_for_people_who_are_signed_in():
    assert Client().post(URL, {"text": HOW_TO}, content_type="application/json").status_code == 401


@pytest.mark.feature("assistant")
def test_nothing_is_stored_or_logged(ask, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    with CaptureQueriesContext(connection) as queries:
        assert text_of(ask(write=True))
        assert ask(model="refuse", write=True)[-1][0] == "error"
        assert ask(title="MARKER-KEY").status_code == 400
        assert ask(HOW_TO * 200).status_code == 422
    of_the_test = ("SAVEPOINT", "RELEASE", "instance_configurations", "django_session", "sessions", "last_login")
    changes = [query["sql"] for query in queries if not query["sql"].startswith("SELECT")]
    assert [sql for sql in changes if not any(word in sql for word in of_the_test)] == []
    assert not any("MARKER" in query["sql"] for query in queries)
    written = caplog.text + "".join(capfd.readouterr())
    assert URL in written
    for secret in ("MARKER", "Send request", "at the top of the sidebar", "Your work", "SECRET"):
        assert secret not in written
