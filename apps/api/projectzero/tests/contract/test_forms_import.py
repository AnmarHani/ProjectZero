# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (imported pytest fixtures)

"""Forms that begin as a file or at Google Forms."""

import json
from datetime import date, datetime
from io import BytesIO
from urllib.parse import parse_qsl, urlsplit

import pytest
from django.dispatch import receiver
from openpyxl import Workbook

from projectzero.auto.flow_models import Connection
from projectzero.forms import events, google
from projectzero.forms.form_models import Answer, Form
from projectzero.forms.google_models import GoogleSource
from projectzero.tests.contract.test_connections_api import SCOPES, apps, come_back, signed_in, told  # noqa: F401
from projectzero.tests.contract.test_forms import lina, omar, sara, upload  # noqa: F401
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from projectzero.tests.net import net  # noqa: F401
from projectzero.tests.unit.test_form_google import BODY, ask, said

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("forms")]

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
GOOGLE, ID = "forms.googleapis.com", "1AbCdEfGhIjKlMnOpQrStUvWxYz0123"
ADDRESS = f"https://docs.google.com/forms/d/{ID}/edit"


def book(*rows):
    made, file = Workbook(), BytesIO()
    for row in rows:
        made.active.append(row)
    for cell in (cell for row in made.active.iter_rows() for cell in row if cell.data_type == "f"):
        cell.data_type = "s"  # What a person typed is saved as text.
    made.save(file)
    return file.getvalue()


ASKED = ("How was it?", "Which drinks?", "Which café?", "Your words", "Visit", "Come again?")


def as_microsoft_saves_it(*answers):
    """Answer `n` was sent on December `n` at five past nine."""
    rows = [["ID", "Start time", "Completion time", "Email", "Name", *ASKED]]
    for n, answer in enumerate(answers, 1):
        rows.append([n, datetime(2026, 12, n, 9), datetime(2026, 12, n, 9, 5), "anonymous", None, *answer])
    return book(*rows)


SURVEY = as_microsoft_saves_it(
    [5, "Latte;Mocha;", "Harbour", "Fine", date(2026, 11, 30), "Yes"],
    [4, "Latte;", "Harbour", "Less sugar", date(2026, 12, 1), "No"],
    [3, "Mocha;Tea;", "Station", "=1+1", date(2026, 12, 2), "Yes"],
    [5, "Tea;Latte;", "Station", None, date(2026, 12, 3), "Yes"],
    [1, "Mocha;", "Harbour", "Hello", None, "Yes"],
)


def send(user, path, content=SURVEY, name="Winter_drinks.xlsx", type=XLSX, **values):
    return upload(user, f"forms/import/{path}", content, name, type, **values)


def test_a_file_with_answers(sara):
    shown = send(sara, "look/").json()
    assert (shown["title"], shown["layout"], shown["rows"]) == ("Winter drinks", "answers", 5)
    kinds = {column["name"]: column["type"] for column in shown["columns"]}
    assert kinds == {
        "ID": "skip", "Start time": "skip", "Completion time": "sent_at", "Email": "skip", "Name": "skip",
        "How was it?": "scale", "Which drinks?": "choices", "Which café?": "choice", "Your words": "short_text",
        "Visit": "date", "Come again?": "yes_no",
    }  # fmt: skip
    drinks = next(column for column in shown["columns"] if column["name"] == "Which drinks?")
    assert sorted(drinks["options"]) == ["Latte", "Mocha", "Tea"] and drinks["left_out"] == 0
    assert not Form.objects.exists()

    made = send(sara, "", title="Drinks", answers="true")
    assert made.status_code == 201, made.content
    form = Form.objects.get()
    assert (form.name, form.owner, form.state, form.live.number) == ("Drinks", sara, "closed", 1)
    items = {item["title"]: item for item in form.draft["items"]}
    assert tuple(items) == ASKED
    answers = list(form.answers.order_by("sent_at"))
    assert [answer.day.isoformat() for answer in answers] == [f"2026-12-0{day}" for day in range(1, 6)]
    third = answers[2].values
    labels = {option["id"]: option["label"] for option in items["Which drinks?"]["options"]}
    assert [labels[id] for id in third[items["Which drinks?"]["id"]]] == ["Mocha", "Tea"]
    assert (third[items["How was it?"]["id"]], third[items["Come again?"]["id"]]) == (3, True)
    # The person reads what was written, whatever a spreadsheet would make of it.
    assert third[items["Visit"]["id"]] == "2026-12-02"
    assert caller(sara)("GET", f"forms/{form.id}/summary/").status_code == 200


def test_the_kinds_can_be_corrected(sara):
    columns = [{"at": 5, "type": "stars"}, {"at": 7, "type": "short_text"}, {"at": 8, "type": "number"}]
    shown = send(sara, "look/", columns=json.dumps(columns)).json()
    found = {column["at"]: column for column in shown["columns"]}
    assert (found[5]["type"], found[7]["type"], found[8]["type"]) == ("stars", "short_text", "number")
    assert (found[5]["left_out"], found[7]["options"], found[8]["left_out"]) == (0, [], 4)
    assert send(sara, "", columns=json.dumps([{"at": 5, "type": "file"}])).status_code == 422
    assert send(sara, "", columns="{").status_code == 422
    # Without the answers it is a draft like any other.
    form = Form.objects.get(id=send(sara, "", columns=json.dumps(columns)).json()["id"])
    assert (form.state, form.live, form.name) == ("draft", None, "Winter drinks") and not Answer.objects.exists()


def test_dates_that_do_not_say_which_part_is_the_day(sara):
    file = "When?\n03/04/2026\n05/06/2026\n".encode()
    [column] = send(sara, "look/", file, "a.csv", "text/csv").json()["columns"]
    assert (column["type"], column["order"]) == ("date", "dmy")
    order = json.dumps([{"at": 0, "type": "date", "order": "mdy"}])
    form = send(sara, "", file, "a.csv", "text/csv", columns=order, answers="true").json()
    [item] = form["draft"]["items"]
    assert sorted(answer.values[item["id"]] for answer in Answer.objects.all()) == ["2026-03-04", "2026-05-06"]


def test_a_list_of_questions(sara):
    file = book(
        ["Question", "Type", "Options", "Required", "Help"],
        ["Your name?", "Text", None, "yes", None],
        ["Which size?", "Dropdown", "S; M; L", "no", "For the shirt"],
        ["Which days?", "Checkboxes", "Sunday, Monday", None, None],
        ["Lunch", "Section", None, None, "What you eat"],
        ["Hungry?", "yes/no", None, None, None],
        [None, "Text", None, None, None],
        ["Anything else?", "something", None, None, None],
    )
    shown = send(sara, "look/", file).json()
    assert shown["layout"] == "questions" and "columns" not in shown
    kinds = ["short_text", "dropdown", "choices", "section", "yes_no", "short_text"]
    assert [question["type"] for question in shown["questions"]] == kinds
    items = send(sara, "", file, answers="true").json()["draft"]["items"]
    assert items[0]["required"] and not items[1]["required"] and items[1]["help"] == "For the shirt"
    assert [option["label"] for option in items[2]["options"]] == ["Sunday", "Monday"]
    assert Form.objects.get().state == "draft"


def test_a_file_that_is_none(sara):
    assert refusal(send(sara, "look/", b"\x00\x01", "a.xlsx")) == (422, "unreadable")
    assert refusal(send(sara, "", b"\n\n", "a.csv", "text/csv")) == (422, "empty")
    assert refusal(send(sara, "", b"ID\n1\n", "a.csv", "text/csv", columns='[{"at": 0, "type": "skip"}]')) == (
        422,
        "no_questions",
    )
    assert send(None, "look/").status_code == 401


def test_arabic_answers(sara):
    file = "طابع زمني,كيف كانت الزيارة؟,هل تعود؟\n" + "2026/12/01 10:00,ممتازة,نعم\n2026/12/02 11:00,جيدة,لا\n" * 3
    shown = send(sara, "look/", file.encode("utf-8-sig"), "زيارة.csv", "text/csv").json()
    assert [column["type"] for column in shown["columns"]] == ["sent_at", "choice", "yes_no"]
    form = send(sara, "", file.encode("cp1256"), "زيارة.csv", "text/csv", answers="true").json()
    assert (form["name"], form["draft"]["language"], form["answers"]) == ("زيارة", "ar", 6)


# Google Forms.


@pytest.fixture
def heard():
    found = []

    @receiver(events.answered)
    def hear(sender, form, answer, changed, **_):
        found.append((answer["id"], changed))

    yield found
    events.answered.disconnect(hear)


def response(id, name, at="2026-12-20T08:00:00.123456789Z"):
    return {"responseId": id, "lastSubmittedTime": at, "answers": {"a": said(name), "f": said("7")}}


def work():
    for source in GoogleSource.objects.all():
        google._work({"source": str(source.id)})


def test_a_form_of_google_with_its_answers(sara, net, apps):
    ask_as = caller(sara)
    assert ask_as("GET", "forms/google/").json() == {"state": "signed_out", "account": None, "can_set_up": False}
    assert refusal(ask_as("POST", "forms/google/look/", {"address": ADDRESS})) == (409, "connection_needs_sign_in")
    signed_in(sara, google.ACCOUNT)
    assert ask_as("GET", "forms/google/").json()["state"] == "ready"

    net.on(GOOGLE, BODY)
    shown = ask_as("POST", "forms/google/look/", {"address": ADDRESS}).json()
    assert (shown["title"], shown["lost"], len(shown["questions"])) == ("Winter drinks", ["pictures", "uploads"], 14)
    made = ask_as("POST", "forms/google/import/", {"address": ADDRESS, "answers": True})
    assert made.status_code == 201, made.content
    assert (made.json()["state"], made.json()["answers"]) == ("closed", 0)
    assert made.json()["google"] == {"keeps_on": False, "checked_at": None, "problem": None, "is_changed_here": False}

    first = {"responses": [response("r1", "Omar")], "nextPageToken": "p2"}
    second = {"responses": [response("r2", "Lina", "2026-12-21T08:00:00Z"), response("r3", "")]}
    net.on(GOOGLE, BODY, first, second)
    net.calls.clear()
    work()
    assert [call.path for call in net.calls] == [f"/v1/forms/{ID}", *[f"/v1/forms/{ID}/responses"] * 2]
    assert net.calls[2].query == {"pageSize": "100", "pageToken": "p2"}
    assert sorted(answer.day.isoformat() for answer in Answer.objects.all()) == [
        "2026-12-20",
        "2026-12-20",
        "2026-12-21",
    ]
    # Once was asked for.
    assert not GoogleSource.objects.exists()


def test_keeping_in_step(sara, net, apps, heard):
    signed_in(sara, google.ACCOUNT)
    net.on(GOOGLE, BODY)
    form = caller(sara)("POST", "forms/google/import/", {"address": ADDRESS, "keeps_on": True}).json()
    path = f"forms/{form['id']}/"
    net.on(GOOGLE, BODY, {"responses": [response("r1", "Omar")]})
    work()
    # What was there before is no news.
    assert not heard and Answer.objects.count() == 1

    # Google sends the moment of each answer, so this form cannot promise to keep nothing.
    caller(sara)("DELETE", f"{path}answers/")
    refused = caller(sara)("PATCH", path, {"settings": {"anonymous": True}})
    assert refusal(refused) == (409, "google_not_anonymous")

    more = BODY | {"revisionId": "2", "items": [*BODY["items"], ask("z", "And now?", textQuestion={})]}
    new = [response("r2", "Lina", "2026-12-21T08:00:00Z")]
    net.on(GOOGLE, more, {"responses": new})
    net.calls.clear()
    work()
    assert net.calls[1].query["filter"] == "timestamp > 2026-12-20T08:00:00.123456789Z"
    assert [changed for _, changed in heard] == [False]
    saved = Form.objects.get()
    assert (
        saved.live.number == 2
        and saved.draft["items"][-1]["title"] == "And now?"
        and saved.draft == saved.live.definition
    )

    # An answer that somebody has changed at Google.
    net.on(GOOGLE, more, {"responses": [response("r1", "Omar H", "2026-12-22T08:00:00Z")]})
    work()
    assert [changed for _, changed in heard] == [False, False] and Answer.objects.count() == 2
    net.on(GOOGLE, more, {"responses": [response("r1", "Omar Haddad", "2026-12-22T09:00:00Z")]})
    work()
    assert [changed for _, changed in heard][2:] == [True] and Answer.objects.count() == 2

    # From here on the questions are those of whoever changed them here.
    draft = saved.draft | {"title": "Ours"}
    assert caller(sara)("PATCH", path, {"draft": draft, "revision": saved.revision}).status_code == 200
    net.on(GOOGLE, BODY | {"revisionId": "3"}, {})
    work()
    saved.refresh_from_db()
    assert saved.name == "Ours" and caller(sara)("GET", path).json()["google"]["is_changed_here"]

    assert caller(sara)("DELETE", f"{path}google/").json()["google"] is None
    assert Answer.objects.count() == 2
    assert caller(sara)("POST", f"{path}google/").status_code == 404


def test_what_goes_wrong_at_google(sara, omar, net, apps):
    signed_in(sara, google.ACCOUNT)
    ask_as = caller(sara)
    for status, code in ((403, "refused"), (404, "answered_error")):
        net.on(GOOGLE, (status, {}, {"error": {"message": "no"}}))
        assert refusal(ask_as("POST", "forms/google/look/", {"address": ADDRESS})) == (409, code)
    assert refusal(ask_as("POST", "forms/google/look/", {"address": "https://forms.gle/x"})) == (422, "public_address")

    net.on(GOOGLE, BODY)
    form = ask_as("POST", "forms/google/import/", {"address": ADDRESS, "keeps_on": True}).json()
    path = f"forms/{form['id']}/google/"
    net.on(GOOGLE, (403, {}, {"error": {"message": "no"}}))
    work()
    assert ask_as("GET", f"forms/{form['id']}/").json()["google"]["problem"]["code"] == "refused"
    # Somebody who does not know the form cannot tell that it comes from Google.
    assert caller(omar)("POST", path).status_code == caller(omar)("DELETE", path).status_code == 404
    # Without the account nothing arrives any more.
    assert ask_as("DELETE", "forms/google/").status_code == 204
    net.calls.clear()
    work()
    assert not net.calls and GoogleSource.objects.get().problem == "connection_needs_sign_in"


def test_everybody_may_sign_in_for_a_form_of_their_own(sara, net, apps):
    address = caller(sara)("POST", "forms/google/").json()["url"]
    asked = dict(parse_qsl(urlsplit(address).query))
    # Only to read forms, with the address that the app at Google knows already.
    assert set(asked["scope"].split()) == {"email", *SCOPES[google.ACCOUNT].split()}
    assert asked["redirect_uri"].endswith("/callback/google/")
    # Asking twice does not make two of them.
    caller(sara)("POST", "forms/google/")
    assert Connection.objects.filter(owner=sara).count() == 1

    net.on("oauth2.googleapis.com", told(google.ACCOUNT))
    page = come_back(sara, "google", state=asked["state"], code="c1")
    assert "You are signed in" in page.content.decode()
    state = caller(sara)("GET", "forms/google/").json()
    assert (state["state"], state["account"]) == ("ready", "sara@example.com")


def test_automations_do_not_see_the_account_for_forms(sara, net, apps):
    give(sara, "admin", ORG)
    of_automations, of_forms = signed_in(sara), signed_in(sara, google.ACCOUNT)
    listed = caller(sara)("GET", "automation/connections/").json()["results"]
    assert [row["id"] for row in listed] == [str(of_automations.id)]
    assert caller(sara)("DELETE", f"automation/connections/{of_forms.id}/").status_code == 404
    assert caller(sara)("DELETE", "forms/google/").status_code == 204
    assert Connection.objects.get() == of_automations
