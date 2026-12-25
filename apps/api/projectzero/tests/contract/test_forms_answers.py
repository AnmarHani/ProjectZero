# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (imported pytest fixtures)

"""Reading the answers, and what an anonymous form keeps."""

import csv
import io
import json
import logging
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from openpyxl import load_workbook

from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.forms import upkeep
from projectzero.forms.form_models import Answer, Answered, AnswerFile, Form
from projectzero.ins import source_form_answers
from projectzero.tests.contract.test_forms import lina, omar, sara, upload  # noqa: F401
from projectzero.tests.desk import caller, refusal
from projectzero.tests.form_kit import ANSWERS, item, publish, quick_proof, send, visitor  # noqa: F401
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("forms")]


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


@pytest.fixture
def ask(sara):
    return caller(sara)


def of(summary, id):
    return next(question for question in summary["questions"] if question["id"] == id)


def test_the_summary_says_what_people_said(ask, sara):
    lines = {
        "rows": [{"id": "food", "label": "Food"}, {"id": "place", "label": "Place"}],
        "columns": [{"id": "good", "label": "Good"}, {"id": "poor", "label": "Poor"}],
    }
    form = publish(
        sara,
        [
            item("colour", "choice", other=True),
            item("several", "choices"),
            item("again", "yes_no"),
            item("likely", "scale", low=0, high=10),
            item("price", "number"),
            item("order", "ranking"),
            item("grid", "table", **lines),
            item("when", "date"),
            item("words", "long_text"),
            item("whom", "person"),
            item("nobody", "short_text"),
        ],
    )
    first = {
        "colour": "blue1",
        "several": ["blue1", "gold1"],
        "again": True,
        "likely": 10,
        "price": 1.5,
        "order": ["gold1", "blue1", "green1"],
        "grid": {"food": "good", "place": "poor"},
        "when": "2027-01-10",
        "words": "Good",
        "whom": str(sara.id),
    }
    second = first | {
        "colour": {"other": "Pink"},
        "several": ["gold1"],
        "again": False,
        "likely": 3,
        "price": 4,
        "order": ["gold1", "green1", "blue1"],
        "grid": {"food": "good"},
        "words": "Bad",
    }
    for values in (first, second):
        assert send(ask, form, values, seconds=60).status_code == 201
    summary = ask("GET", f"forms/{form.id}/summary/").json()
    assert (summary["count"], summary["hidden"], summary["seconds"]) == (2, False, 60)
    counts = lambda id: [(bar["key"], bar["count"]) for bar in of(summary, id)["bars"]]  # noqa: E731
    assert counts("colour") == [("blue1", 1), ("green1", 0), ("gold1", 0), ("other", 1)]
    assert of(summary, "colour")["texts"] == ["Pink"]
    assert counts("several") == [("blue1", 1), ("green1", 0), ("gold1", 2)]
    assert counts("again") == [(True, 1), (False, 1)]
    assert of(summary, "likely")["nps"] == {"score": 0, "promoters": 1, "passives": 0, "detractors": 1}
    assert (of(summary, "price")["average"], of(summary, "price")["sum"]) == (2.75, 5.5)
    assert sum(bar["count"] for bar in of(summary, "price")["bars"]) == 2
    assert [(row["key"], row["place"]) for row in of(summary, "order")["ranked"]] == [
        ("gold1", 1.0), ("blue1", 2.5), ("green1", 2.5)
    ]  # fmt: skip
    assert [row["counts"] for row in of(summary, "grid")["rows"]] == [[2, 0], [0, 1]]
    assert counts("when") == [("2027-01-10", 2)]
    assert sorted(of(summary, "words")["texts"]) == ["Bad", "Good"]
    assert of(summary, "whom")["bars"][0]["label"] == "Sara"
    assert of(summary, "nobody")["answers"] == 0


def test_answers_keep_the_questions_they_were_given_to(ask, sara):
    form = publish(sara)
    send(ask, form)
    items = [item("name", "short_text", "Your name?"), item("colour", "short_text", "Which colour then?")]
    ask("PATCH", f"forms/{form.id}/", {"draft": {"title": "x", "items": items}, "revision": 1})
    ask("POST", f"forms/{form.id}/publish/")
    send(ask, form, {"name": "Omar", "colour": "mint"}, version=2)
    summary = ask("GET", f"forms/{form.id}/summary/").json()
    assert {(question["title"], question["type"], question["asked"]) for question in summary["questions"]} >= {
        ("Your name?", "short_text", True), ("How was it?", "scale", False)
    }  # fmt: skip
    rows = ask("GET", f"forms/{form.id}/answers/").json()["results"]
    assert {row["values"]["colour"]["text"] for row in rows} == {"Blue", "mint"}
    old = next(row for row in rows if row["version"] == 1)
    seen = ask("GET", f"forms/{form.id}/answers/{old['id']}/").json()
    assert [question["title"] for question in seen["items"]][1] == "Which colour?"


def test_filters(ask, sara, omar):
    # The IDs are words that the database layer knows.
    form = publish(sara, [item("contains", "choices", other=True), item("range", "number"), item("exact", "yes_no")])
    send(ask, form, {"contains": ["blue1", "gold1"], "range": 5, "exact": True})
    send(caller(omar), form, {"contains": [{"other": '100% "müde"'}], "range": 7, "exact": False})
    path = f"forms/{form.id}/answers/"
    count = lambda query: ask("GET", f"{path}?{query}").json()["count"]  # noqa: E731
    assert [count(f"question=contains&value={value}") for value in ("blue1", "gold1", "green1", "other")] == [
        1,
        1,
        0,
        1,
    ]
    assert [count(f"question=range&value={value}") for value in (5, 6, 7)] == [1, 0, 1]
    assert [count(f"question=exact&value={value}") for value in ("true", "false")] == [1, 1]
    assert [count(f"question={question}") for question in ("contains", "nothing")] == [2, 0]
    assert [count(f"q={words}") for words in ("Omar", "%22müde", "100%25", "zzz")] == [1, 1, 1, 0]
    today = Answer.objects.first().day
    assert [count(f"from={today}"), count(f"to={today - timedelta(days=1)}")] == [2, 0]
    for bad in ("question=1' or 1", "from=yesterday", "offset=-1", "question=__class__"):
        assert ask("GET", f"{path}?{bad}").status_code == 422, bad


def test_the_database_is_asked_the_same_for_any_number_of_answers(ask, sara, django_assert_max_num_queries):
    form = publish(sara, [item("whom", "person")])
    for _ in range(12):
        send(ask, form, {"whom": str(sara.id)})
    with django_assert_max_num_queries(25):
        ask("GET", f"forms/{form.id}/answers/")
    with django_assert_max_num_queries(25):
        ask("GET", f"forms/{form.id}/summary/")


def test_exports(ask, sara, omar):
    marks = [{"id": "good", "label": "Good"}, {"id": "poor", "label": "Poor"}]
    grid = item("grid", "table", rows=[{"id": "food", "label": "Food"}], columns=marks)
    form = publish(sara, [item("name", "short_text", "=Name"), item("price", "number"), grid])
    send(caller(omar), form, {"name": '=HYPERLINK("http://x")', "price": -3, "grid": {"food": "good"}})
    send(ask, form, {"name": "@SUM(1)", "price": 2.5})
    path = f"forms/{form.id}/answers/export/"

    text = ask("POST", path, {"format": "csv"})
    assert text["Cache-Control"] == "no-store" and "Team lunch" in text["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(text.content.decode("utf-8-sig"))))
    assert rows[0][:2] == ["Person", "Sent"] and rows[0][-1] == "A question [Food]"
    assert not any(cell[:1] in ("=", "@", "+") for row in rows for cell in row)
    assert {row[0] for row in rows[1:]} == {"Omar", "Sara"}

    book = load_workbook(io.BytesIO(ask("POST", path, {"format": "xlsx"}).content))
    cells = [cell for row in book.active.iter_rows() for cell in row]
    assert all(cell.data_type != "f" for cell in cells)
    assert {-3, 2.5} <= {cell.value for cell in cells}
    assert ask("POST", path, {"format": "exe"}).status_code == 422
    assert AuditEntry.objects.filter(action="form.answers_exported").count() == 2


def test_deleting_answers(ask, sara, omar):
    form = publish(sara, settings={"once": True})
    send(caller(omar), form)
    [row] = ask("GET", f"forms/{form.id}/answers/").json()["results"]
    other = publish(sara)
    assert ask("DELETE", f"forms/{other.id}/answers/{row['id']}/").status_code == 404
    assert ask("DELETE", f"forms/{form.id}/answers/{row['id']}/").status_code == 204
    assert ask("GET", f"forms/{form.id}/count/").json() == {"count": 0}
    # Whoever had answered may do it again.
    assert send(caller(omar), form).status_code == 201


NAMELESS = {"anonymous": True, "once": True}


def everything():
    """Every row of every table as text, but for the tables that tell who works here and who was where."""
    known_for = {"users", "profiles", "sessions", "pz_access", "workspaces", "django_session"}
    with connection.cursor() as cursor:
        for table in connection.introspection.table_names(cursor):
            if table in known_for:
                continue
            cursor.execute(f'SELECT row_to_json(t)::text FROM "{table}" t')
            for [row] in cursor.fetchall():
                yield table, row


def test_nothing_joins_a_person_to_an_anonymous_answer(sara, omar, lina, caplog):
    """Everything that is kept anywhere after Omar has answered, looked through for Omar."""
    form = publish(sara, settings=NAMELESS)
    OrgSettings.get()  # The first page that anybody opens makes this row.
    before = {row for _, row in everything()}
    marks = {str(omar.id), omar.id.hex, "omar@example.com", "203.0.113.77", "Canary browser"}
    names = ("plane.api.request", "django.request", "django.server", "uvicorn.access")
    kept = []

    class Keep(logging.Handler):
        def emit(self, record):
            kept.append(json.dumps(vars(record), default=str) + record.getMessage())

    handler = Keep()
    for name in names:
        logging.getLogger(name).addHandler(handler)
    try:
        ask = caller(omar)
        headers = {"User-Agent": "Canary browser", "X-Forwarded-For": "203.0.113.77"}
        call = lambda method, path, body=None: ask(method, path, body, **headers)  # noqa: E731
        assert call("GET", f"f/{form.key}/").json()["keeps"] == "that_you_answered"
        assert send(call, form, seconds=77).status_code == 201
        assert refusal(send(call, form)) == (409, "answered_before")
        assert call("GET", f"f/{form.key}/").json()["state"] == "answered"
    finally:
        for name in names:
            logging.getLogger(name).removeHandler(handler)
    assert not any(form.key in line or any(mark in line for mark in marks) for line in kept)

    new = [(table, row) for table, row in everything() if row not in before]
    # One table says that Omar has answered, another one what somebody has. Nothing else is new.
    assert {table for table, _ in new} == {"pz_form_answer", "pz_form_answered"}
    [answer] = [json.loads(row) for table, row in new if table == "pz_form_answer"]
    assert not any(mark in json.dumps(answer) for mark in marks)
    assert {key for key, value in answer.items() if value is not None} == {
        "id", "form_id", "version_id", "anonymous", "held", "values", "day"
    }  # fmt: skip
    [answered] = [json.loads(row) for table, row in new if table == "pz_form_answered"]
    assert answered == {"form_id": str(form.id), "people": [str(omar.id)]}
    assert not AuditEntry.objects.filter(actor_id=omar.id).exists()

    assert not in_cache()


def in_cache():
    client = cache.client.get_client()
    return [key + (client.get(key) or b"") for key in client.scan_iter("*form*")]


def test_nothing_of_a_visitor_is_kept(sara):
    form = publish(sara, settings={"anonymous": True, "who": "anybody"})
    OrgSettings.get()
    before = {row for _, row in everything()}
    ask = visitor(**{"User-Agent": "Canary browser", "X-Forwarded-For": "203.0.113.77"})
    assert ask("GET", f"f/{form.key}/").json()["keeps"] == "nothing"
    assert send(ask, form, proof=True, seconds=77).status_code == 201
    [(table, row)] = [(table, row) for table, row in everything() if row not in before]
    assert table == "pz_form_answer"
    assert {key for key, value in json.loads(row).items() if value is not None} == {
        "id", "form_id", "version_id", "anonymous", "held", "values", "day"
    }  # fmt: skip
    # The cache counts how many came in this hour, and does not say from where.
    held = in_cache()
    assert held and not any(mark in line for line in held for mark in (b"203.0.113", b"Canary", str(form.id).encode()))


def test_who_has_answered_stands_in_no_order(sara, omar, lina, make_user):
    form = publish(sara, settings=NAMELESS)
    people = [omar, lina, sara, *(make_user(f"p{n}@example.com") for n in range(4))]
    for user in people:
        assert send(caller(user), form).status_code == 201
    kept = Answered.objects.get().people
    assert kept == sorted(kept) and len(kept) == len(people)
    assert {field.name for field in Answered._meta.fields} == {"form", "people"}


def test_the_database_refuses_a_name_on_an_anonymous_answer(sara, omar):
    from django.db import IntegrityError, transaction

    form = publish(sara, settings=NAMELESS)
    send(caller(omar), form)
    for wrong in ({"person": omar}, {"sent_at": timezone.now()}, {"seconds": 3}):
        with pytest.raises(IntegrityError), transaction.atomic():
            Answer.objects.update(**wrong)


def test_a_file_never_belongs_to_an_anonymous_form(ask, sara, omar):
    form = publish(sara, settings=NAMELESS)
    Form.objects.filter(id=form.id).update(settings=form.settings)
    assert upload(omar, f"f/{form.key}/files/", question="name").status_code == 404
    path = f"forms/{form.id}/"
    ask("PATCH", path, {"draft": {"title": "x", "items": [item("photo", "file")]}, "revision": 1})
    assert refusal(ask("POST", f"{path}publish/")) == (422, "not_ready")
    assert not AnswerFile.objects.exists()


def test_fewer_than_five_anonymous_answers_are_only_counted(ask, sara, omar, make_user):
    form = publish(sara, settings=NAMELESS)
    path = f"forms/{form.id}/"
    people = [omar, *(make_user(f"p{n}@example.com") for n in range(4))]
    for user in people[:4]:
        send(caller(user), form, ANSWERS | {"name": "Canary text"})
    one = str(Answer.objects.first().id)
    assert ask("GET", f"{path}summary/").json() == {"count": 4, "waiting": 4, "hidden": True, "questions": []}
    assert ask("GET", f"{path}answers/?q=Canary").json() == {
        "count": 4,
        "hidden": True,
        "results": [],
        "next_cursor": None,
    }
    assert ask("GET", f"{path}answers/{one}/").status_code == 404
    assert refusal(ask("POST", f"{path}answers/export/", {"format": "csv"})) == (422, "too_few")

    send(caller(people[4]), form)
    assert len(ask("GET", f"{path}answers/").json()["results"]) == 5
    assert ask("GET", f"{path}answers/{one}/").json()["person"] is None
    exported = ask("POST", f"{path}answers/export/", {"format": "csv"}).content.decode("utf-8-sig")
    assert exported.splitlines()[0].startswith("Day,")


def test_new_anonymous_answers_appear_five_together(ask, sara, make_user):
    form = publish(sara, settings=NAMELESS)
    path, seen = f"forms/{form.id}/", []
    for n in range(11):
        send(caller(make_user(f"p{n}@example.com")), form)
        summary = ask("GET", f"{path}summary/").json()
        assert ask("GET", f"{path}count/").json()["count"] == summary["count"] == n + 1
        seen.append(ask("GET", f"{path}answers/").json()["count"] if not summary["hidden"] else 0)
        assert seen[-1] in (0, summary["count"] - summary["waiting"])
    assert seen == [0, 0, 0, 0, 5, 5, 5, 5, 5, 10, 10]
    assert source_form_answers.readable(sara.id).count() == 10
    # The day of an answer is no secret, so on the next one all of them are there.
    upkeep._run({})
    assert ask("GET", f"{path}summary/").json()["waiting"] == 1
    Answer.objects.update(day=timezone.now().date() - timedelta(days=1))
    upkeep._run({})
    assert ask("GET", f"{path}answers/").json()["count"] == 11


def test_anonymous_answers_come_in_no_order(ask, sara, make_user):
    form = publish(sara, settings=NAMELESS)
    for n in range(10):
        send(caller(make_user(f"p{n}@example.com")), form, ANSWERS | {"name": f"text {n:02}"})
    listed = [row["id"] for row in ask("GET", f"forms/{form.id}/answers/").json()["results"]]
    assert listed == sorted(listed)
    texts = of(ask("GET", f"forms/{form.id}/summary/").json(), "name")["texts"]
    in_order_of_ids = Answer.objects.order_by("id").values_list("values__name", flat=True)
    assert texts == list(in_order_of_ids)


def test_a_form_with_answers_stays_as_anonymous_as_it_was(ask, sara, omar):
    for anonymous in (True, False):
        form = publish(sara, settings={"anonymous": anonymous})
        send(caller(omar), form)
        refused = ask("PATCH", f"forms/{form.id}/", {"settings": {"anonymous": not anonymous}})
        assert refusal(refused) == (409, "has_answers")


def test_the_owner_is_told_once_a_day(sara, omar):
    form = publish(sara, settings=NAMELESS)
    send(caller(omar), form)
    assert not Notification.objects.filter(receiver=sara).exists()
    assert not Job.objects.filter(kind__startswith="forms").exists()
    Answer.objects.update(day=timezone.now().date() - timedelta(days=1))
    for _ in range(2):
        upkeep._run({})
    [notice] = Notification.objects.filter(receiver=sara)
    assert "omar" not in json.dumps([notice.title, notice.message, notice.data], default=str).lower()


def test_files_that_nobody_sent_are_deleted(sara, omar):
    form = publish(sara, [item("photo", "file"), item("name", "short_text")])
    old, new = (upload(omar, f"f/{form.key}/files/", question="photo").json()["id"] for _ in range(2))
    AnswerFile.objects.filter(id=old).update(created_at=timezone.now() - timedelta(days=2))
    upkeep._run({})
    assert [str(id) for id in AnswerFile.objects.values_list("id", flat=True)] == [new]


def test_an_answer_outlives_the_person(ask, sara, omar):
    form = publish(sara)
    send(caller(omar), form)
    Answer.objects.update(person=None)
    [row] = ask("GET", f"forms/{form.id}/answers/").json()["results"]
    assert row["person"] is None and row["values"]["name"]["text"] == "Sara"
