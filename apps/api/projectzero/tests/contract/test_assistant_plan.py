# SPDX-License-Identifier: AGPL-3.0-only

"""An instruction becomes a plan of checked and signed actions."""

import json
import logging
import uuid
from datetime import date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.ai import budget, client, dates, limits, prompts
from projectzero.ai.assistant import plan, seal, sight, sources
from projectzero.core import i18n
from projectzero.items import second_names
from projectzero.tests.ai import left_by
from projectzero.tests.give import ORG, give, lend
from projectzero.tests.office import NOTES, _empty_line, ask, make_project, marks, of, office, stick, task, told  # noqa: F401
from plane.db.models import Issue, IssueComment, Label, Project, State, Sticky

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]

OWNERS_SENTENCE = (
    "take all my stickies and organize it as organized tasks for example, and put the first two as on progress. "
    "and complete the last two"
)
IN_ARABIC = "خذ كل ملاحظاتي اللاصقة ورتّبها كمهام منظمة، وضع أول اثنتين قيد التنفيذ، وأكمل آخر اثنتين"
ARABIC_NOTES = (
    "الاتصال بالمطبعة بخصوص الصناديق المتأخرة",
    "مقاسات لافتات المعرض، والسؤال لدى لينا",
    "حجز الشاحنة ليوم الخميس",
    "إرسال قائمة الأسعار إلى عمر",
    "تجديد اسم النطاق",
)
TURN = "Turn my stickies into tasks"
TODAY = date(2026, 12, 17)


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setattr(dates, "today", lambda user=None: TODAY)


def names(events):
    return [name for name, _ in events]


def create(n, title="Task", **more):
    return {"do": "create", "from": n, "title": title, **more}


# The owner's example


@pytest.mark.feature("assistant")
@pytest.mark.feature("assistant")
@pytest.mark.parametrize("sentence, notes", [(OWNERS_SENTENCE, NOTES), (IN_ARABIC, ARABIC_NOTES)])
def test_the_owners_example(office, ask, fake_ai, sentence, notes):  # noqa: F811
    stuck = stick(office.sara, office.workspace, *notes)
    in_arabic = [
        create(n, title, **({"status": status} if status else {}))
        for n, (title, status) in enumerate(
            zip(notes, ("قيد التنفيذ", "قيد التنفيذ", None, "مكتملة", "مكتمل"), strict=True), 1
        )
    ]
    before = timezone.now()
    events = ask(sentence, project=office.web, says=in_arabic if sentence == IN_ARABIC else None)

    assert names(events) == ["kind", "read", "plan", *["step"] * 5, "done"]
    assert events[0][1]["kind"] == "do" and events[-1][1]["steps"] == 5
    assert events[1][1] == {
        "what": "stickies",
        "used": 5,
        "of": 5,
        "lines": [
            {"n": n, "kind": "sticky", "id": str(sticky.id), "text": text}
            for n, (sticky, text) in enumerate(zip(stuck, notes, strict=True), 1)
        ],
    }
    [head] = of("plan", events)
    assert head["target"] == {"kind": "project", "id": str(office.web.id)}
    lasts = datetime.fromisoformat(head["expires_at"]) - before
    assert timedelta(minutes=30) <= lasts < timedelta(minutes=31)

    states = office.web.states
    expected = [states[group] for group in ("started", "started", "unstarted", "completed", "completed")]
    for n, (step, state, text) in enumerate(zip(of("step", events), expected, notes, strict=True), 1):
        action = {
            "kind": "item.create",
            "checked": True,
            "can_run": True,
            "why_not": None,
            "fields": {
                "project_id": str(office.web.id),
                "title": step["fields"]["title"],
                "description": text,
                "state_id": str(state.id),
            },
            "thing": None,
            "before": {},
            "from": {"kind": "sticky", "n": n},
            "readers": {"project_id": str(office.web.id), "members": 4},
            "marks": [],
            "needs": [],
            "after": [],
        }
        assert step == {"n": n, "signed": step["signed"], **action}
        assert seal.read(office.sara, step["signed"]) == (head["id"], n, action)
    assert of("step", events)[1]["fields"]["title"] in ("Collect banner sizes for the fair", notes[1])


@pytest.mark.parametrize("project", [None, "closed", "missing", "read only"])
def test_without_a_project_they_become_personal_tasks(office, ask, fake_ai, project):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    read_only = make_project(office.workspace, "Library", "LIB")
    give(office.sara, "reader", {"project": read_only.id})
    where = {"closed": office.finance, "missing": uuid.uuid4(), "read only": read_only}.get(project)
    events = ask(OWNERS_SENTENCE, project=where)
    assert of("plan", events)[0]["target"] == {"kind": "personal"}
    steps = of("step", events)
    assert [(step["kind"], step["readers"], step["from"]["n"]) for step in steps] == [
        ("personal.create", None, n) for n in range(1, 6)
    ]
    assert [step["fields"].get("done") for step in steps] == [None, None, None, True, True]
    assert [marks(step) for step in steps] == [{("done", "no_status_here", "on progress")}] * 2 + [set()] * 3
    assert steps[2]["fields"] == {"title": "Book the van for Thursday", "notes": NOTES[2]}


@pytest.mark.feature("assistant")
def test_a_closed_project_is_like_one_that_does_not_exist(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    lent = Issue.objects.create(name="Lent", project=office.finance, state=office.finance.states["backlog"])
    lend(office.sara, lent.id)

    def answer(project):
        events = ask(OWNERS_SENTENCE, project=project)
        changing = {"id", "expires_at", "signed", "seconds"}
        return [(name, {k: v for k, v in data.items() if k not in changing}) for name, data in events]

    assert answer(office.finance) == answer(uuid.uuid4()) == answer(None)
    assert fake_ai.requests[0] == fake_ai.requests[1] == fake_ai.requests[2]


# What goes to the AI server


@pytest.mark.feature("assistant")
@pytest.mark.feature("assistant")
def test_what_goes_out(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    task(office.sara, "MARKER of her own tasks")
    ask(OWNERS_SENTENCE, project=office.web)
    [request] = fake_ai.requests
    system, user = told(fake_ai)
    assert system.startswith("Turn the instruction") and ", ".join(prompts.STATUSES) in system
    assert user == (
        "Today: Thursday 2026-12-17\n"
        "<<<\n" + "".join(f"{n} | sticky | {text}\n" for n, text in enumerate(NOTES, 1)) + f">>>\n{OWNERS_SENTENCE}"
    )
    assert request["max_tokens"] == 819
    schema = request["response_format"]["json_schema"]["schema"]
    assert schema == prompts.plan_schema(True, project=True)
    assert "under" in schema["properties"]["steps"]["items"]["anyOf"][0]["properties"] and '"s1"' in system
    assert "under" not in prompts.plan_schema(True)["properties"]["steps"]["items"]["anyOf"][0]["properties"]
    assert request["chat_template_kwargs"] == {"enable_thinking": False}

    everything = json.dumps([fake_ai.requests, fake_ai.headers], ensure_ascii=False).lower()
    ids = [office.web.id, office.sara.id, office.workspace.id, *Sticky.objects.values_list("id", flat=True)]
    for private in (
        "marker",
        "@",
        "adam",
        "vera",
        "sara",
        "mansour",
        "website",
        "northwind",
        "finance",
        *map(str, ids),
    ):
        assert private not in everything, private


def test_without_a_schema(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    says = "Here is the plan:\n```json\n" + json.dumps({"steps": [create(1), create(2)]}) + "\n```"
    events = ask(OWNERS_SENTENCE, project=office.web, schema_ok=False, says=says)
    assert "response_format" not in fake_ai.requests[0]
    assert [step["from"]["n"] for step in of("step", events)] == [1, 2]
    assert of("note", events) == []


@pytest.mark.parametrize("language", ["en", "ar"])
def test_the_instruction_fits(language):
    sentence = {"en": OWNERS_SENTENCE, "ar": IN_ARABIC}[language]
    line = sources.Line(1, "sticky", None, "a >>>> b", "a >>>> b")
    [system, user] = prompts.plan(sentence, [line], TODAY)
    assert budget.estimate(system["content"]) <= budget.PLAN_INSTRUCTION_TOKENS
    assert system["content"].startswith({"en": "Turn", "ar": "المطلوب"}[language])
    assert (
        user["content"].splitlines()[0]
        == {"en": "Today: Thursday 2026-12-17", "ar": "اليوم: الخميس 2026-12-17"}[language]
    )
    assert user["content"].count(">>>") == 1
    [system, user] = prompts.plan(sentence, [], TODAY)
    assert "<<<" not in system["content"] + user["content"] and '"from"' not in system["content"]


def test_the_model_hears_only_statuses_that_we_can_read():
    from projectzero.ai import states

    assert all(states.group(name) for name in prompts.STATUSES)


# What is read


@pytest.mark.feature("assistant")
def test_twenty_of_thirty_four_stickies(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *(f"Note {n}" for n in range(1, 35)))
    events = ask(TURN, project=office.web, says=[create(n % 20 + 1, f"Task {n}") for n in range(60)])
    [read] = of("read", events)
    assert (read["used"], read["of"], len(read["lines"])) == (20, 34, 20)
    assert "20 | sticky | Note 20\n" in told(fake_ai)[1] and "Note 21" not in told(fake_ai)[1]
    assert [step["n"] for step in of("step", events)] == list(range(1, 51))
    assert of("note", events) == [{"code": "left_out", "used": 50, "of": 60}]
    assert events[-1][0] == "done" and events[-1][1]["steps"] == 50


def test_fewer_lines_where_the_model_reads_little(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *(f"{n} {'x' * 150}" for n in range(20)))
    [read] = of("read", ask(TURN, project=office.web, says=[create(1)], LLM_CONTEXT_TOKENS="2048"))
    assert 5 < read["used"] < 10 and read["of"] == 20
    assert fake_ai.requests[0]["max_tokens"] == 409


def test_a_long_sticky_goes_out_in_part_and_is_kept_whole(office, ask, fake_ai):  # noqa: F811
    text = "Call the shop<br>about " + "boxes " * 60 + "&amp; more"
    stick(office.sara, office.workspace, text, "", "<b>Short</b>")
    events = ask(TURN, project=office.web, says=[create(1), {"do": "create", "from": 2}, create(3)])
    whole = "about " + "boxes " * 60 + "& more"
    assert told(fake_ai)[1].splitlines()[2:5] == [
        "1 | sticky | Call the shop",
        f"2 | sticky | {' '.join(whole.split())[:160].strip()}",
        "3 | sticky | Short",
    ]
    assert (of("read", events)[0]["used"], of("read", events)[0]["of"]) == (3, 4), "one is empty"
    first, cut, short = of("step", events)
    assert first["fields"]["description"] == "Call the shop"
    assert cut["fields"]["description"] == whole
    assert marks(cut) == {("title", "cut", "")} and marks(short) == set()
    assert cut["fields"]["title"].startswith("about boxes")


def test_the_order_of_the_stickies_page(office):  # noqa: F811
    first, second = stick(office.sara, office.workspace, "First", "Second")
    Sticky.objects.filter(id=second.id).update(sort_order=first.sort_order + 1, name="Named")
    stick(office.sara, office.workspace, "Gone")[0].delete()
    assert [own.text for own in sight.stickies(office.sara)] == ["Named\nSecond", "First"]


def test_personal_tasks_go_into_a_project(office, ask, fake_ai):  # noqa: F811
    task(office.sara, "Later", due_on=date(2026, 12, 30))
    task(office.sara, "Sooner", notes="With Lina", due_on=date(2026, 12, 20))
    task(office.sara, "MARKER done", done_at=timezone.now())
    sentence = "Turn my personal tasks into work items"
    events = ask(sentence, project=office.web, says=[create(1, who="lina")])
    assert "1 | personal | Sooner With Lina\n2 | personal | Later\n>>>" in told(fake_ai)[1]
    assert "MARKER" not in str(fake_ai.requests)
    [step] = of("step", events)
    assert step["fields"]["assignee_ids"] == [str(office.lina.id)]
    assert step["from"] == {"kind": "personal", "n": 1} and step["readers"]["members"] == 4

    asked = len(fake_ai.requests)
    events = ask(sentence)
    assert names(events) == ["kind", "read", "error"] and events[-1][1]["code"] == "cannot_do_this"
    assert len(fake_ai.requests) == asked, "they are personal tasks already"
    stick(office.sara, office.workspace, "Note")
    events = ask("Turn my stickies and my personal tasks into tasks", says=[create(1), create(2)])
    assert [step["from"]["kind"] for step in of("step", events)] == ["sticky"]
    assert [read["what"] for read in of("read", events)] == ["stickies", "personal"]


@pytest.mark.feature("ai_tasks")
def test_pasted_notes(office, ask, fake_ai):  # noqa: F811
    text = "Make a task of each\n\n- Call the shop by friday\n  2) Ask lina about sizes \n• Third"
    events = ask(text, project=office.web, says=[create(1, due="friday"), create(2, who="Lina")])
    assert told(fake_ai)[1].splitlines()[1:] == [
        "<<<",
        "1 | note | Call the shop by friday",
        "2 | note | Ask lina about sizes",
        "3 | note | Third",
        ">>>",
        "Make a task of each",
    ]
    [read] = of("read", events)
    assert (read["what"], read["used"], read["of"]) == ("notes", 3, 3) and read["lines"][0]["id"] is None
    first, second = of("step", events)
    assert first["fields"]["target_date"] == "2026-12-18" and first["from"] == {"kind": "note", "n": 1}
    assert second["fields"]["assignee_ids"] == [str(office.lina.id)] and second["readers"]


@pytest.mark.feature("ai_tasks")
def test_a_plain_sentence(office, ask, fake_ai):  # noqa: F811
    says = [{"do": "create", "title": "Order toner", "due": "tomorrow", "priority": "high"}]
    events = ask("Order toner by tomorrow, it is urgent", project=office.web, says=says)
    assert names(events) == ["kind", "plan", "step", "done"]
    assert told(fake_ai)[1] == "Today: Thursday 2026-12-17\nOrder toner by tomorrow, it is urgent"
    [step] = of("step", events)
    assert step["from"] is None and step["readers"] is None
    assert step["fields"] == {
        "project_id": str(office.web.id),
        "title": "Order toner",
        "priority": "high",
        "state_id": str(office.web.states["unstarted"].id),
        "target_date": "2026-12-18",
    }
    [step] = of("step", ask("Order toner by tomorrow", says=says))
    assert step["fields"] == {"title": "Order toner", "priority": "high", "due_on": "2026-12-18"}


@pytest.mark.parametrize("sentence", [TURN, "Turn my personal tasks into work items"])
def test_nothing_to_read(office, ask, fake_ai, sentence):  # noqa: F811
    stick(office.sara, office.workspace, "", " ")
    events = ask(sentence, project=office.web)
    assert events[-1] == ("error", {"code": "nothing_found", "message": i18n.t("ai.nothing_found", "en")})
    assert fake_ai.requests == [] and limits.left_this_hour(office.sara.id) == 100


# The place


@pytest.mark.parametrize(
    "sentence, expected",
    [
        ("Turn my stickies into tasks in website relaunch", "web"),
        ("Turn my stickies into tasks in «Website relaunch»", "web"),
        ("Turn my stickies into tasks in Website relaunch 2", "second"),
        ("Put my stickies into المعرض", "fair"),
        ("حوّل ملاحظاتي اللاصقة إلى مهام للمعرض", "fair"),
        ("Turn my stickies into tasks in Finance", None),
        ("Turn my stickies into tasks in Library", None),
        ("Turn my stickies into tasks", None),
        ("Turn my stickies into websites relaunched", None),
        ("Turn my stickies into tasks in Twins", None),
    ],
)
def test_a_project_that_the_sentence_names(office, ask, sentence, expected):  # noqa: F811
    stick(office.sara, office.workspace, "Note")
    rows = {"second": "Website relaunch 2", "fair": "المعرض", "tasks": "Tasks", "twin": "Twins", "other twin": "twins"}
    made = {key: make_project(office.workspace, name, f"P{n}") for n, (key, name) in enumerate(rows.items())}
    for project in made.values():
        give(office.sara, "editor", {"project": project.id})
    give(office.sara, "reader", {"project": make_project(office.workspace, "Library", "LIB").id})
    made["web"] = office.web
    [head] = of("plan", ask(sentence, says=[create(1)]))
    assert head["target"].get("id") == (str(made[expected].id) if expected else None)


@pytest.mark.parametrize("sentence", ["Turn my stickies into personal tasks", "حوّل ملاحظاتي اللاصقة إلى مهام شخصية"])
def test_personal_tasks_on_request(office, ask, fake_ai, sentence):  # noqa: F811
    stick(office.sara, office.workspace, "Note")
    task(office.sara, "MARKER")
    events = ask(sentence, project=office.web, says=[create(1)])
    assert of("plan", events)[0]["target"] == {"kind": "personal"}
    assert "MARKER" not in str(fake_ai.requests)


# Words and values


@pytest.mark.feature("assistant")
@pytest.mark.feature("assistant")
def test_words_become_values_or_marks(office, ask):  # noqa: F811
    label, two = (Label.objects.create(name=name, project=office.web) for name in ("fair", "print"))
    second_names.put(two, "طباعة")
    State.objects.create(name="Waiting for supplier", group="started", project=office.web, color="#0", sequence=9)
    waiting = State.objects.get(name="Waiting for supplier")
    stick(office.sara, office.workspace, "Ask Lina or adam or omar about the fair and the print, طباعة, me? or lina?")
    cases = [
        ({"who": "LINA"}, {"assignee_ids": [str(office.lina.id)]}, set()),
        ({"who": "lina?"}, {"assignee_ids": [str(office.lina.id)]}, {("assignee_ids", "guess", "lina?")}),
        ({"who": "me"}, {"assignee_ids": [str(office.sara.id)]}, set()),
        ({"who": "omar"}, {}, {("assignee_ids", "nobody_found", "omar")}),
        ({"who": "Lina Mansour"}, {}, {("assignee_ids", "not_your_words", "Lina Mansour")}),
        ({"who": "vera"}, {}, {("assignee_ids", "not_your_words", "vera")}),
        ({"labels": ["Fair", "طباعة", "print"]}, {"label_ids": [str(label.id), str(two.id)]}, set()),
        (
            {"labels": ["fair", "boxes", "the"]},
            {"label_ids": [str(label.id)]},
            {("label_ids", "not_your_words", "boxes"), ("label_ids", "nobody_found", "the")},
        ),
        ({"due": "next friday"}, {"target_date": "2026-12-25"}, set()),
        ({"due": "soon"}, {}, {("target_date", "not_a_date", "soon")}),
        ({"status": "waiting for supplier"}, {"state_id": str(waiting.id)}, set()),
        ({"priority": "Urgent"}, {"priority": "urgent"}, set()),
        ({"priority": "very"}, {}, set()),
    ]
    events = ask(TURN, project=office.web, says=[create(1, **more) for more, _, _ in cases])
    plain = {
        "project_id": str(office.web.id),
        "title": "Task",
        "state_id": str(office.web.states["unstarted"].id),
        "description": sight.stickies(office.sara)[0].text,
    }
    for step, (more, fields, marked) in zip(of("step", events), cases, strict=True):
        assert (step["fields"], marks(step)) == ({**plain, **fields}, marked), more
    [step] = of("step", ask(TURN, project=office.web, says=[create(1, status="blocked")]))
    assert marks(step) == {("state_id", "no_such_status", "blocked")} and "state_id" not in step["fields"]


def test_two_people_of_one_name(office, ask, make_user):  # noqa: F811
    other = make_user("lina2@office.example.com", display_name="lina")
    give(other, "editor", {"project": office.web.id})
    stick(office.sara, office.workspace, "Ask Lina")
    [step] = of("step", ask(TURN, project=office.web, says=[create(1, who="lina")]))
    assert marks(step) == {("assignee_ids", "several_found", "lina")}


def test_her_own_stickies_do_not_mean_that_the_work_is_hers(office, ask):  # noqa: F811
    stick(office.sara, office.workspace, "Note")
    [step] = of("step", ask(TURN, project=office.web, says=[create(1, who="me")]))
    assert "assignee_ids" not in step["fields"] and step["marks"] == []
    [step] = of("step", ask(f"{TURN} and give them to me", project=office.web, says=[create(1, who="me")]))
    assert step["fields"]["assignee_ids"] == [str(office.sara.id)]


def test_a_personal_task_has_no_people_and_no_labels(office, ask):  # noqa: F811
    stick(office.sara, office.workspace, "Ask Lina about the fair")
    [step] = of("step", ask(TURN, says=[create(1, who="Lina", labels=["fair"], status="todo")]))
    assert step["fields"] == {"title": "Task", "notes": "Ask Lina about the fair"}
    assert marks(step) == {
        ("assignee_ids", "nobody_found", "Lina"),
        ("label_ids", "nobody_found", "fair"),
        ("done", "no_status_here", "todo"),
    }


def test_titles_are_plain_and_short(office, ask):  # noqa: F811
    stick(office.sara, office.workspace, "See https://ours.test/manual")
    titles = [
        "<b>Read</b>\n the  <img src=x onerror=y> https://ours.test/manual",
        "Open https://elsewhere.test/secret",
        "x" * 300,
        "<script>steal()</script>",
    ]
    steps = of("step", ask(TURN, project=office.web, says=[create(1, title) for title in titles]))
    assert [step["fields"]["title"] for step in steps] == [
        "Read the https://ours.test/manual",
        "Open",
        "x" * 255,
        "See https://ours.test/manual",
    ]
    assert [marks(step) for step in steps] == [set(), set(), {("title", "cut", "")}, set()]


def test_a_kind_of_step_can_be_added_once():
    with pytest.raises(ValueError):
        plan.register_step("create", lambda *args: None)


# Answers that are not whole


def test_each_action_goes_out_before_the_next_is_written(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    written = []

    def when(event):
        if event[0] == "step":
            written.append(fake_ai.written)
            fake_ai.go_on = True

    events = ask(TURN, project=office.web, model="plan_slow_steps", when=when)
    assert written == [1, 2]
    assert [step["fields"]["title"] for step in of("step", events)] == ["First", "Second"]


def test_half_of_an_answer(office, ask):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    events = ask(TURN, project=office.web, model="plan_half")
    assert [(step["n"], step["fields"]["title"]) for step in of("step", events)] == [(1, "Good"), (2, "Also good")]
    assert of("note", events) == [{"code": "dropped", "used": 2, "of": 7}]
    assert events[-1][0] == "done" and "SECRET" not in str(events)


def test_an_answer_without_steps(office, ask):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    events = ask(TURN, project=office.web, model="plan_garbage")
    message = i18n.t("ai.assistant_ai_unreadable", "en")
    assert names(events) == ["kind", "read", "error"]
    assert events[-1][1] == {"code": "ai_unreadable", "message": message}
    events = ask(TURN, project=office.web, says=[create(9), {"do": "create"}, {"do": "change", "from": 1}])
    assert of("note", events) == [{"code": "dropped", "used": 0, "of": 3}]
    assert names(events)[-1] == "error" and of("plan", events) == []


@pytest.mark.feature("assistant")
def test_what_had_arrived_stays_when_time_runs_out(office, ask, monkeypatch):  # noqa: F811
    monkeypatch.setattr(client, "TOTAL_SECONDS", 1)
    stick(office.sara, office.workspace, *NOTES)
    events = ask(TURN, project=office.web, model="plan_slow_steps")
    assert names(events) == ["kind", "read", "plan", "step", "error"]
    assert events[-1][1]["code"] == "cut_short"
    assert seal.read(office.sara, of("step", events)[0]["signed"])[1] == 1


@pytest.mark.feature("assistant")
def test_stopping_stops_the_ai_server(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    ask(TURN, project=office.web, model="plan_slow_steps", when=lambda event: event[0] == "step" and "leave")
    assert left_by(fake_ai) == ["plan_slow_steps"]
    assert limits._valkey().zcard(limits.RUNNING) == 0


# What it never does


@pytest.mark.feature("assistant")
@pytest.mark.parametrize(
    "sentence, text",
    [
        ("Delete my stickies", "cannot_delete_sticky"),
        ("Please delete the project Finance", "cannot_delete"),
        ("Reject request IT-4", "cannot_approve"),
        ("احذف ملاحظاتي اللاصقة", "cannot_delete_sticky"),
    ],
)
def test_the_ai_server_is_not_asked_for_what_the_assistant_never_does(office, ask, fake_ai, sentence, text):  # noqa: F811
    stick(office.sara, office.workspace, *NOTES)
    error = ("error", {"code": "cannot_do_this", "message": i18n.t(f"ai.{text}", "en")})
    assert ask(sentence, project=office.web)[1:] == [error]
    assert fake_ai.requests == [] and limits.left_this_hour(office.sara.id) == 100


@pytest.mark.parametrize("why", [*prompts.REASONS, "anything", None])
def test_the_model_says_that_it_is_something_else(office, ask, why):  # noqa: F811
    nothing = {"do": "nothing"} | ({"why": why} if why else {})
    events = ask("Do what is best", project=office.web, says=[nothing])
    text = i18n.t(f"ai.cannot_{why if why in prompts.REASONS else 'unclear'}", "en")
    assert events[1:] == [("error", {"code": "cannot_do_this", "message": text})]
    stick(office.sara, office.workspace, "Note")
    assert names(ask(TURN, project=office.web, says=[nothing, create(1)])) == ["kind", "read", "plan", "step", "done"]


# What the person gets from `sight`


@pytest.mark.feature("assistant")
@pytest.mark.feature("assistant")
def test_what_sara_sees_and_what_she_does_not(office):  # noqa: F811
    sara, vera, web, finance = office.sara, office.vera, office.web, office.finance
    mine = Issue.objects.create(name="Hers", project=web, state=web.states["backlog"])
    lent = Issue.objects.create(name="MARKER lent", project=finance, state=finance.states["backlog"])
    IssueComment.objects.create(issue=lent, project=finance, comment_html="<p>MARKER</p>")
    lend(sara, lent.id)
    assert sight.item(sara, mine.id) == sight.Item("Hers", "", [])
    assert sight.item(vera, lent.id).comments == ["MARKER"]
    for id in (lent.id, uuid.uuid4()):
        assert sight.item(sara, id) is None
    for id in (finance.id, uuid.uuid4()):
        assert sight.project(sara, id) is None and sight.place(sara, "project", id) is None
        assert not sight.can_add(sara, id)

    seen = sight.project(sara, web.id)
    assert (seen.id, seen.name, seen.members_count) == (web.id, "Website relaunch", 4)
    assert [state["name"] for state in seen.states] == ["Backlog", "Todo", "In Progress", "Done", "Cancelled"]
    assert {member["id"] for member in seen.members} == {sara.id, office.lina.id, office.adam.id}, "Vera only reads"
    assert sight.can_add(sara, web.id) and sight.can_add_anywhere(sara)
    assert sight.project(vera, web.id).name == seen.name and not sight.can_add(vera, web.id)
    Project.objects.filter(id=web.id).update(archived_at=timezone.now())
    assert sight.project(sara, web.id) is None and not sight.can_add_anywhere(sara)


@pytest.mark.feature("assistant")
def test_an_org_admin_sees_no_more(office, ask, fake_ai, make_user):  # noqa: F811
    admin = make_user("boss@office.example.com")
    give(admin, "admin", ORG)
    assert sight.open_to_add(admin) == {} and sight.project(admin, office.web.id) is None
    assert sight.stickies(admin) == sight.personal_tasks(admin) == []
    events = ask(TURN, user=admin, project=office.web)
    assert of("error", events)[0]["code"] == "nothing_found" and fake_ai.requests == []


@pytest.mark.feature("assistant")
def test_nothing_is_stored_or_logged(office, ask, caplog, capfd):  # noqa: F811
    stick(office.sara, office.workspace, "MARKER-STICKY")
    caplog.set_level(logging.DEBUG)
    with CaptureQueriesContext(connection) as queries:
        assert names(ask(f"{TURN} MARKER-SENTENCE", project=office.web, says=[create(1, "MARKER")]))[-1] == "done"
        assert names(ask(TURN, project=office.web, model="plan_garbage"))[-1] == "error"
    of_the_test = ("SAVEPOINT", "RELEASE", "instance_configurations", "django_session", "sessions", "last_login")
    changes = [query["sql"] for query in queries if not query["sql"].startswith("SELECT")]
    assert [sql for sql in changes if not any(word in sql for word in of_the_test)] == []
    assert "MARKER" not in caplog.text + "".join(capfd.readouterr())


@pytest.mark.parametrize("project", [False, True])
def test_multiline_sticky_proposes_each_line_once_even_when_model_groups_them(office, ask, fake_ai, project):  # noqa: F811
    from projectzero.items.personal_models import PersonalTask
    from projectzero.tests.contract.test_assistant_run import confirm, states

    note = (
        "Book van\r\n  \n- [x] Call print shop<br/>• Draft agenda</p>"
        '<ul data-type="taskList"><li data-type="taskItem" data-checked="true">'
        '<label><input type="checkbox" checked><span></span></label><div><p>مراجعة <b>الملف</b></p></div></li>'
        '<li data-type="taskItem" data-checked="false"><p>Book van</p></li></ul><p>☐ Next step'
    )
    [original] = stick(office.sara, office.workspace, note)
    text = ["Book van", "Call print shop", "Draft agenda", "مراجعة الملف", "Book van", "Next step"]
    events = ask(
        TURN if project else IN_ARABIC,
        project=office.web if project else None,
        says=[create(3, "Draft agenda", priority="high"), create(3, "Duplicate")],
    )
    [read] = of("read", events)
    assert read["of"] == read["used"] == len(text)
    assert [line["text"] for line in read["lines"]] == text
    assert {line["id"] for line in read["lines"]} == {str(original.id)}
    assert all(f"{n} | sticky | {s}\n" in told(fake_ai)[1] for n, s in enumerate(text, 1))
    steps = of("step", events)
    assert [s["from"]["n"] for s in steps] == list(range(1, len(text) + 1))
    assert [s["fields"]["description" if project else "notes"] for s in steps] == text
    assert [s["fields"]["title"] for s in steps] == text
    assert steps[2]["fields"]["priority"] == "high"
    assert not any(s["fields"].get("done") for s in steps)
    assert bool(steps[0]["readers"]) == project
    assert not Issue.objects.exists() and not PersonalTask.objects.of(office.sara.id).exists()
    selected = [{"signed": steps[i]["signed"], "fields": {}, "anyway": False} for i in (1, 3)]
    assert states(confirm(office.sara, selected)) == [(2, "done", None), (4, "done", None)]
    tasks = (
        Issue.objects.values_list("name", flat=True)
        if project
        else PersonalTask.objects.of(office.sara.id).values_list("title", flat=True)
    )
    assert set(tasks) == {text[1], text[3]}
    assert Sticky.objects.get(id=original.id).description_html == original.description_html


def test_sticky_lines_share_the_read_limit(office, ask, fake_ai):  # noqa: F811
    stick(office.sara, office.workspace, "<br>".join(f"Line {n}" for n in range(1, 25)))
    events = ask(TURN, says=[create(1)])
    [read] = of("read", events)
    assert (read["used"], read["of"]) == (20, 24)
    assert len(of("step", events)) == 20
    assert "Line 21" not in told(fake_ai)[1]
