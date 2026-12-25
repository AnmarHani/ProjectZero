# SPDX-License-Identifier: AGPL-3.0-only

import socket

import pytest
from django.test import Client

from projectzero.ai import fill, limits, prompts, sse
from projectzero.core import i18n
from projectzero.tests.ai import call, left_by, put

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("arabic")]

URL = "/api/pz/ai/fill"
FORM = [
    {"n": 1, "text": "Human resources", "about": "department", "to": "ar"},
    {"n": 2, "text": "Who looks after people.\nAnd their pay.", "about": "description", "to": "ar", "max": 2000},
    {"n": 3, "text": "الشؤون المالية", "about": "department", "to": "en"},
]


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com", first_name="Sara", last_name="Haddad")


@pytest.fixture(autouse=True)
def empty_line(monkeypatch):
    monkeypatch.setattr(limits, "ASK_AGAIN_SECONDS", 0.05)
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)


@pytest.fixture
def ask(fake_ai, sara):
    """`ask(lines)`: Sara's call. The answer is the events, or the whole response when it is a refusal."""

    def run(lines=FORM, *, model="fill", url=None, on="1", context="4096", **options):
        put(LLM_ENABLED=on, LLM_BASE_URL=url or fake_ai.url, LLM_MODEL=model, LLM_CONTEXT_TOKENS=context)
        run.response, events = call(sara, URL, {"lines": lines}, **options)
        return run.response if events is None else events

    return run


def filled(events):
    return {data["n"]: data["text"] for name, data in events if name == "line"}


# The answer


def test_each_text_comes_back_in_the_other_language_as_soon_as_its_line_is_complete(ask, fake_ai):
    events = ask()
    assert filled(events) == {
        1: "=Human resources",
        2: "=Who looks after people.\nAnd their pay.",
        3: "=الشؤون المالية",
    }
    assert events[-1] == ("done", {"failed": []})
    assert ask.response["Content-Type"] == "text/event-stream"
    assert limits._valkey().zcard(limits.RUNNING) == 0


def test_each_direction_is_one_call_in_the_language_of_its_texts(ask, fake_ai):
    ask()
    to_arabic, to_english = fake_ai.requests
    assert to_arabic["messages"][0]["content"].startswith(
        "Translate each numbered line of the next message into Arabic"
    )
    assert to_arabic["messages"][1]["content"] == (
        "1. (name of a department) Human resources\n2. (description) Who looks after people. ¶ And their pay."
    )
    assert to_english["messages"][0]["content"].startswith("المطلوب: ترجمة كل سطر مرقّم")
    assert "الإنجليزية" in to_english["messages"][0]["content"]
    assert to_english["messages"][1]["content"] == "3. (اسم إدارة) الشؤون المالية"
    # Only the texts go out; the model thinks no minutes away.
    assert set(to_arabic) <= {"model", "messages", "max_tokens", "stream", "extra_body"}


def test_a_long_form_is_sent_in_parts_that_fit(ask, fake_ai):
    lines = [
        {"n": n, "text": f"Question number {n} of the form, a little long", "about": "question", "to": "ar"}
        for n in range(1, 41)
    ]
    events = ask(lines, context="800")
    assert len(fake_ai.requests) > 1
    assert sorted(filled(events)) == list(range(1, 41))
    assert events[-1] == ("done", {"failed": []})
    numbers = [request["messages"][1]["content"].count("\n") + 1 for request in fake_ai.requests]
    assert sum(numbers) == 40


def test_a_text_too_long_for_any_part_is_not_sent(ask, fake_ai):
    long = {"n": 9, "text": "word " * 390, "about": "description", "to": "ar", "max": 5000}
    events = ask([FORM[0], long], context="800")
    assert filled(events) == {1: "=Human resources"}
    assert events[-1] == ("done", {"failed": [9]})
    assert "word" not in fake_ai.requests[0]["messages"][1]["content"]


def test_code_checks_every_line_that_comes_back(ask, fake_ai):
    lines = [{"n": n, "text": f"Option {n}", "about": "option", "to": "ar", "max": 20} for n in range(1, 9)]
    fake_ai.says = (
        "Here you are:\n"
        "2) الخيار ٢\n"
        "9. a number that was not asked\n"
        "1. <b>bold</b>\n"
        "3. " + "ط" * 21 + "\n"
        "4.    \n"
        "5. الأول\n"
        "5. الثاني\n"
        "6. see https://elsewhere.test/x\n"
        "7. &lt;b&gt;\n"
        "8: الخيار ٨"
    )
    events = ask(lines)
    assert filled(events) == {2: "الخيار ٢", 5: "الأول", 8: "الخيار ٨"}
    assert events[-1] == ("done", {"failed": [1, 3, 4, 6, 7]})


def test_a_link_that_the_text_already_had_may_stay(ask, fake_ai):
    fake_ai.says = "1. انظر https://ours.test/help"
    events = ask([{"n": 1, "text": "See https://ours.test/help", "about": "help", "to": "ar"}])
    assert filled(events) == {1: "انظر https://ours.test/help"}


# What is refused


@pytest.mark.parametrize(
    "lines",
    [
        [],
        [{**FORM[0], "about": "password"}],
        [{**FORM[0], "to": "fr"}],
        [{**FORM[0], "text": ""}],
        [{**FORM[0], "max": 0}],
        [{**FORM[0], "where": "pz_org_department"}],
        [FORM[0], {**FORM[2], "n": 1}],
        [{**FORM[0], "n": n} for n in range(1, 402)],
    ],
)
def test_what_cannot_be_filled_is_refused_before_anything_is_sent(ask, fake_ai, lines):
    response = ask(lines)
    assert (response.status_code, response.json()["code"]) == (422, "invalid")
    assert fake_ai.requests == []


def test_off(ask, fake_ai):
    response = ask(on="0")
    assert (response.status_code, response.json()["code"]) == (409, "ai_off")
    assert fake_ai.requests == []


def test_only_for_people_who_are_signed_in():
    assert Client().post(URL, {"lines": FORM}, content_type="application/json").status_code == 401


def test_one_press_counts_once_toward_the_hourly_limit(ask, sara, monkeypatch):
    counted = []
    monkeypatch.setattr(limits, "check_hourly", lambda user_id, count=True: counted.append(user_id))
    ask(context="800")
    assert counted == [sara.id]


# Stopping and failing


def test_stop_stops_the_ai_server(ask, fake_ai, monkeypatch):
    monkeypatch.setattr(sse, "KEEP_ALIVE_SECONDS", 0.2)
    assert ask(model="slow", when=lambda event: "leave") == [": still here"]
    assert left_by(fake_ai) == ["slow"]
    assert limits._valkey().zcard(limits.RUNNING) == 0


def test_a_failure_keeps_what_came_and_names_the_rest_in_the_persons_language(ask, sara):
    sara.profile.language = "ar"
    sara.profile.save()
    with socket.create_server(("0.0.0.0", 0)) as free:
        port = free.getsockname()[1]
    events = ask(url=f"http://{socket.gethostbyname(socket.gethostname())}:{port}")
    message = i18n.t("ai.fill_ai_unreachable", "ar")
    assert events == [("error", {"code": "ai_unreachable", "message": message, "failed": [1, 2, 3]})]
    assert limits._valkey().zcard(limits.RUNNING) == 0


def test_every_context_word_exists_in_both_languages():
    assert list(prompts.FILL_ABOUT["en"]) == list(prompts.FILL_ABOUT["ar"]) == list(fill.ABOUT)


def test_context_keeps_short_options_tied_to_the_right_question(ask, fake_ai):
    events = ask([{"n": 5, "text": "Large", "about": "option", "context": "Which size?\n(Work shirt)", "to": "ar"}])
    assert filled(events) == {5: "=Large"}
    assert (
        fake_ai.requests[0]["messages"][1]["content"]
        == "5. (answer to choose in a form: Which size? （Work shirt）) Large"
    )


def test_a_run_of_many_calls_counts_as_many(ask, fake_ai, sara):
    def long(count):
        # As long as one part may be, so each line is a call of its own.
        return [{"n": n, "text": "word " * 390, "about": "help", "to": "ar", "max": 5000} for n in range(1, count + 1)]

    before = limits.left_this_hour(sara.id)
    ask(long(11))
    assert before - limits.left_this_hour(sara.id) == 2

    refused = ask(long(fill.MOST_PARTS + 1))
    assert (refused.status_code, refused.json()["code"]) == (422, "text_too_long")
    assert before - limits.left_this_hour(sara.id) == 2, "what is refused does not count"
