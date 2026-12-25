# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""What the steps that use a connection send to other services, and what they make of the answers."""

import json
import logging
from urllib.parse import unquote

import pytest
import requests
from freezegun import freeze_time

from projectzero.auto.flow import connections
from projectzero.auto.flow_models import Connection, FlowRun
from projectzero.core import email_rules
from projectzero.core.models import OrgSettings
from projectzero.org import changes, departments
from projectzero.tests.contract.test_connections_api import HOOK, SHOP, TEAMS_HOOK, WORD, apps, signed_in  # noqa: F401
from projectzero.tests.desk import caller, refusal
from projectzero.tests.flows import (  # noqa: F401
    ROOT, done, draft, flow, make_task, node, output, seen, settle, start, try_out,
)  # fmt: skip
from projectzero.tests.give import give, take
from projectzero.tests.net import net  # noqa: F401
from projectzero.tests.office import office  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
START = node("n1", "manual")
SHEETS, GRAPH, FILE = "sheets.googleapis.com", "graph.microsoft.com", "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"


@pytest.fixture
def sara(office):
    office.sara.grant = give(office.sara, MANAGE, {"project": office.web.id})
    return office.sara


def own(user, **given):
    return connections.create(user, SHOP | given)


def hook(user, kind, address):
    return connections.create(user, {"kind": kind, "name": kind, "secret": address})


def run(user, place, *steps, **input):
    return start(flow(user, place, START, *steps), **input)


def error(run):
    assert run.status == "failed", run.status
    return run.error


def said(run):
    return run.steps.get(status="failed").error_text


# Any web service.


def test_calling_a_web_service(office, sara, net, caplog):
    caplog.set_level(logging.DEBUG)
    net.on("api.example.com", {"id": 7, "echo": f"Bearer {WORD}"})
    values = node("n2", "set_values", rows=[{"name": "a", "value": 'x", "admin": "yes'}, {"name": "n", "value": "5"}])
    call = node(
        "n3",
        "http",
        method="POST",
        url="https://api.example.com/orders/{{ steps.n2.a }}?x=1",
        connection=str(own(sara).id),
        query=[{"name": "q", "value": "{{ steps.n2.a }}"}],
        headers=[{"name": "X-Kind", "value": "طلب"}],
        body="json",
        json='{"title": "{{ steps.n2.a }}", "count": "{{ steps.n2.n | plus: 0 }}"}',
    )
    made = run(sara, office.web, values, call)
    assert made.status == "done", made.error
    [sent] = net.calls
    assert unquote(sent.path) == '/orders/x", "admin": "yes' and sent.query == {"x": "1", "q": 'x", "admin": "yes'}
    assert sent.json == {"title": 'x", "admin": "yes', "count": 5} and sent.headers["x-kind"] == "طلب"
    assert sent.headers["authorization"] == f"Bearer {WORD}"
    assert output(made, "n3") == {
        "status": 200,
        "headers": {"content-type": "application/json"},
        "body": {"id": 7, "echo": "Bearer …"},
    }
    shown = caller(sara)("GET", f"automation/runs/{made.id}/").content.decode()
    assert "MARKER" not in shown + caplog.text


@pytest.mark.parametrize(
    "given, body, type",
    [
        (
            {"body": "form", "form": [{"name": "a", "value": "1&b=2"}]},
            b"a=1%26b%3D2",
            "application/x-www-form-urlencoded",
        ),
        ({"body": "text", "text": "سارة"}, "سارة".encode(), "text/plain; charset=utf-8"),
        ({"body": "text", "text": "a", "headers": [{"name": "Content-Type", "value": "text/csv"}]}, b"a", "text/csv"),
        ({"body": "none"}, b"", None),
        ({"method": "GET"}, b"", None),
    ],
)
def test_what_is_sent(office, sara, net, given, body, type):
    net.on("api.example.com", (200, {"Content-Type": "text/plain"}, "fine"))
    made = run(sara, office.web, node("n2", "http", **{"method": "PUT", "url": "https://api.example.com/", **given}))
    assert output(made, "n2")["body"] == "fine", made.error
    assert (net.calls[0].body, net.calls[0].headers.get("content-type")) == (body, type)
    assert "authorization" not in net.calls[0].headers


def test_an_error_answer_goes_through_its_own_way(office, sara, net):
    net.on("api.example.com", (404, {}, {"message": "No such order"}))
    step = {"url": "https://api.example.com/"}
    made = run(sara, office.web, node("n2", "http", **step))
    assert error(made) == "answered_error" and said(made) == "404: No such order"
    made = run(sara, office.web, node("n2", "http", any_status=True, **step))
    assert output(made, "n2")["status"] == 404
    words = node("n3", "set_values", rows=[{"name": "why", "value": "{{ steps.n2.message }}"}])
    made = start(
        flow(sara, office.web, START, node("n2", "http", on_error="path", **step), words, lines="n1 n2, n2:error n3")
    )
    assert made.status == "done" and "404: No such order" in output(made, "n3")["why"], made.error


def test_the_status_chooses_the_way(office, sara, net):
    branches = [{"key": "gone", "is": "404, 410"}, {"key": "late", "is": "*04"}, {"key": "ours", "is": "5xx"}]
    call = node("n2", "http", url="https://api.example.com/", branches=branches)
    ends = [node(f"n{i}", "set_values", rows=[{"name": "k", "value": "{{ steps.n2.status }}"}]) for i in range(3, 8)]
    lines = "n1 n2, n2:gone n3, n2:late n4, n2:ours n5, n2:next n6"
    rule = flow(sara, office.web, START, call, *ends[:4], lines=lines)
    for status, end in ((410, "n3"), (404, "n3"), (204, "n4"), (504, "n4"), (500, "n5"), (201, "n6")):
        net.on("api.example.com", (status, {}, "" if status == 204 else {"message": "Said"}))
        made = start(rule)
        assert [row[0] for row in done(made)] == ["n2", end], status
        assert output(made, end)["k"] == status
    # What no way was made for fails, and stops the run as long as nothing follows there.
    for status in (401, 302):
        net.on("api.example.com", (status, {}, {"message": "Said"}))
        assert start(rule).status == "failed", status
    rule = flow(sara, office.web, START, call, *ends, lines=f"{lines}, n2:error n7")
    net.on("api.example.com", (401, {}, {"message": "Who?"}))
    made = start(rule)
    assert (made.status, output(made, "n7")["k"]) == ("done", 401), made.error
    told = output(made, "n2")
    assert (told["body"], told["code"]) == ({"message": "Who?"}, "refused") and "401: Who?" in told["message"]


def test_no_answer_has_failed_too(office, sara, net):
    net.on("api.example.com", requests.ConnectTimeout())
    why = node("n3", "set_values", rows=[{"name": "why", "value": "{{ steps.n2.message }}"}])
    call = node("n2", "http", url="https://api.example.com/", retry={"times": 1, "seconds": 10})
    with freeze_time("2030-01-06 08:00:00") as clock:
        made = start(flow(sara, office.web, START, call, why, lines="n1 n2, n2:error n3"))
        assert made.status == "waiting"
        clock.tick(11)
        settle()
        made.refresh_from_db()
    assert made.status == "done" and output(made, "n3")["why"], made.error
    # "Go on anyway" of earlier flows still leads to the next step.
    call = node("n2", "http", url="https://api.example.com/", on_error="continue")
    after = node("n3", "set_values", rows=[{"name": "k", "value": "v"}])
    assert output(start(flow(sara, office.web, START, call, after)), "n3") == {"k": "v"}


GOOD_CODES = ("4**", "*04", "20x", "404، 410")
BAD_CODES = ("0**", "40", "4***", "404,", "all")


@pytest.mark.parametrize("code", GOOD_CODES + BAD_CODES)
def test_a_status_code_has_three_digits(office, sara, code):
    call = node("n2", "http", url="https://api.example.com/", branches=[{"key": "a", "is": code}])
    found = caller(sara)("GET", f"{ROOT}{draft(sara, office.web, START, call).id}/").json()["problems"]
    codes = [(each["field"], each["code"]) for each in found]
    assert codes == ([] if code in GOOD_CODES else [("branches.0.is", "bad_status_code")])


def test_an_address_out_of_a_value_gets_no_secret(office, sara, net):
    """Whoever sends the data must not choose who gets the secret."""
    net.on("evil.example.com", "ok")
    values = node("n2", "set_values", rows=[{"name": "to", "value": "https://evil.example.com/x"}])
    call = {"url": "{{ steps.n2.to }}", "connection": str(own(sara).id)}
    assert error(run(sara, office.web, values, node("n3", "http", **call))) == "wrong_host" and not net.calls
    del call["connection"]
    assert run(sara, office.web, values, node("n3", "http", **call)).status == "done"


def test_a_flow_uses_only_what_its_author_may_use_now(office, sara, net, workspace):
    with changes.change(workspace.owner) as change:
        department = departments.create(change, code="IT", name_en="IT", name_ar="تقنية المعلومات")
    grant = give(sara, ["dept.settings.manage"], {"department": department.id})
    net.on("api.example.com", "ok")
    row = connections.create(sara, SHOP | {"place": {"department": str(department.id)}})
    rule = flow(sara, office.web, START, node("n2", "http", url="https://api.example.com/", connection=str(row.id)))
    assert start(rule).status == "done"
    take(grant)
    assert error(start(rule)) == "no_connection" and len(net.calls) == 1


def test_problems_are_named_before_publishing(office, sara):
    shop = str(own(sara).id)
    wrong = {
        "bad_header": {"headers": [{"name": "X Y", "value": "a"}]},
        "wrong_host": {"url": "https://other.example.com/", "connection": shop},
        "bad_address": {"url": "ftp://api.example.com/"},
        "bad_json": {"method": "POST", "body": "json", "json": '{"a": {{ trigger.inputs.a }}}'},
        "required": {"url": ""},
        "bad_value": {"method": "TRACE"},
    }
    for code, given in wrong.items():
        rule = draft(sara, office.web, START, node("n2", "http", **{"url": "https://api.example.com/", **given}))
        told = caller(sara)("GET", f"{ROOT}{rule.id}/").json()["problems"]
        assert [each["code"] for each in told] == [code], (code, told)
        assert all(each["message"] and "flows." not in each["message"] for each in told)
        assert refusal(caller(sara)("POST", f"{ROOT}{rule.id}/publish/", seen(rule))) == (400, "has_problems")


# Channels.


def test_writing_in_slack(office, sara, net, caplog):
    caplog.set_level(logging.DEBUG)
    net.on("hooks.slack.com", (200, {}, "ok"), (404, {}, "no_service"))
    step = node(
        "n2", "slack_message", connection=str(hook(sara, "slack", HOOK).id), text="Late: {{ trigger.task.title }}"
    )
    flow(sara, office.web, node("n1", "task_created"), step)
    make_task(office.web, "<!channel> a & b")
    settle()
    assert FlowRun.objects.get().status == "done"
    assert net.calls[0].json == {"text": "Late: &lt;!channel&gt; a &amp; b"} and net.calls[0].path.endswith(
        "MARKERslack"
    )
    make_task(office.web, "Two")
    settle()
    made = FlowRun.objects.order_by("created_at").last()
    assert (error(made), said(made)) == ("answered_error", "404: no_service")
    assert "MARKER" not in str(list(FlowRun.objects.values())) + caplog.text


def test_writing_in_teams(office, sara, net):
    net.on("a.webhook.office.com", (202, {}, ""))
    step = node("n2", "teams_message", connection=str(hook(sara, "teams", TEAMS_HOOK).id), text="One\n\nTwo")
    assert output(run(sara, office.web, step), "n2") == {"sent": True}
    [card] = net.calls[0].json["attachments"]
    assert [block["text"] for block in card["content"]["body"]] == ["One", "Two"]


def test_a_connection_fits_only_its_own_steps(office, sara):
    slack = str(hook(sara, "slack", HOOK).id)
    for kind, given in (("teams_message", {"text": "a"}), ("http", {"url": "https://hooks.slack.com/"})):
        rule = draft(sara, office.web, START, node("n2", kind, connection=slack, **given))
        [told] = caller(sara)("GET", f"{ROOT}{rule.id}/").json()["problems"]
        assert (told["code"], told["field"]) == ("no_connection", "connection")


# Google Sheets.


@pytest.fixture
def sheet(sara, net, apps):
    """A sheet with a title row, as Google answers for it."""
    net.rows = [["Name", "Amount", "", "Name 2"], ["Sara", 5, "x"], ["Lina", "7.0"]]

    def says(call):
        if call.method == "GET":
            only_titles = unquote(call.path).endswith("1:1")
            return 200, {}, {"values": net.rows[:1] if only_titles else net.rows}
        if call.path.endswith(":append"):
            return 200, {}, {"updates": {"updatedRange": "'My ''sheet'!A4:D4"}}
        return 200, {}, {"totalUpdatedCells": 1}

    net.on(SHEETS, says)
    address = f"https://docs.google.com/spreadsheets/d/{FILE}/edit#gid=0"
    return {"connection": str(signed_in(sara).id), "file": address, "sheet": "My 'sheet"}


def test_adding_a_row(office, sara, net, sheet):
    cells = [
        {"column": " amount ", "value": "{{ trigger.inputs.n | plus: 0 }}"},
        {"column": "Name", "value": "=HYPERLINK(1)"},
    ]
    made = run(sara, office.web, node("n2", "sheets_append", cells=cells, **sheet))
    assert output(made, "n2") == {"row": 4}, made.error
    read, wrote = net.calls
    assert unquote(read.path) == f"/v4/spreadsheets/{FILE}/values/'My ''sheet'!1:1"
    assert unquote(wrote.path) == f"/v4/spreadsheets/{FILE}/values/'My ''sheet'!A1:append"
    # A text that looks like a formula stays a text.
    assert wrote.query["valueInputOption"] == "RAW" and wrote.json == {"values": [["=HYPERLINK(1)", None, None, None]]}
    assert {call.headers["authorization"] for call in net.calls} == {"Bearer MARKER-a1"}


def test_changing_a_row(office, sara, net, sheet):
    cells = [{"column": "Name 2", "value": "new"}, {"column": "Name", "value": ""}]
    made = run(sara, office.web, node("n2", "sheets_update", column="Amount", cells=cells, **{**sheet, "is": "7"}))
    assert output(made, "n2") == {"updated": True, "row": 3}, made.error
    data = net.calls[-1].json["data"]
    assert data == [{"range": "'My ''sheet'!D3", "values": [["new"]]}, {"range": "'My ''sheet'!A3", "values": [[""]]}]
    made = run(sara, office.web, node("n2", "sheets_update", column="Amount", cells=cells, **{**sheet, "is": "8"}))
    assert output(made, "n2") == {"updated": False, "row": None} and net.calls[-1].method == "GET"
    empty = node("n2", "sheets_update", column="Amount", cells=cells, **{**sheet, "is": "{{ trigger.inputs.none }}"})
    assert error(run(sara, office.web, empty)) == "required"


def test_reading_rows(office, sara, net, sheet):
    made = run(sara, office.web, node("n2", "sheets_read", **sheet))
    rows = [{"Name": "Sara", "Amount": 5}, {"Name": "Lina", "Amount": "7.0"}]
    assert output(made, "n2") == {"rows": rows, "count": 2}, made.error
    made = run(sara, office.web, node("n2", "sheets_read", range="A2:B9", titles=False, limit=2, **sheet))
    assert output(made, "n2") == {"rows": net.rows[:2], "count": 2}
    assert unquote(net.calls[-1].path).endswith("!A2:B9")
    net.rows = []
    assert output(run(sara, office.web, node("n2", "sheets_read", **sheet)), "n2") == {"rows": [], "count": 0}


def test_columns_that_are_not_there(office, sara, net, sheet):
    step = node("n2", "sheets_append", cells=[{"column": "Nme", "value": "a"}], **sheet)
    made = run(sara, office.web, step)
    assert (error(made), said(made)) == ("no_such_column", "Nme")
    net.rows = []
    assert error(run(sara, office.web, step)) == "no_titles"
    rule = draft(sara, office.web, START, node("n2", "sheets_read", **{**sheet, "file": "https://evil.example.com/"}))
    assert [each["code"] for each in caller(sara)("GET", f"{ROOT}{rule.id}/").json()["problems"]] == ["bad_file"]


# Excel.


@pytest.fixture
def table(sara, net, apps):
    def says(call):
        if "/shares/" in call.path:
            return 200, {}, {"id": "item 1", "parentReference": {"driveId": "b!1"}}
        if call.path.endswith("/columns"):
            return 200, {}, {"value": [{"name": "Name"}, {"name": "Amount"}]}
        if call.path.endswith("/rows/add"):
            return 201, {}, {"index": 3}
        return 200, {}, {"value": [{"values": [["Sara", 5]]}, {"values": [["Lina", ""]]}]}

    net.on(GRAPH, says)
    file = "https://contoso.sharepoint.com/:x:/s/a/Eabc?e=1"
    return {"connection": str(signed_in(sara, "microsoft").id), "file": file, "table": "Table 1"}


def test_excel(office, sara, net, table):
    cells = [{"column": "Name", "value": "=cmd()"}, {"column": "Amount", "value": "-5"}]
    made = run(sara, office.web, node("n2", "excel_append", cells=cells, **table), node("n3", "excel_read", **table))
    assert output(made, "n2") == {"row": 4}, made.error
    assert output(made, "n3") == {"rows": [{"Name": "Sara", "Amount": 5}, {"Name": "Lina", "Amount": ""}], "count": 2}
    share, columns, add, *_ = net.calls
    assert share.path.startswith("/v1.0/shares/u!aHR0cHM6Ly9jb250b3Nv") and "=" not in share.path
    assert add.path == "/v1.0/drives/b%211/items/item%201/workbook/tables/Table%201/rows/add"
    assert add.json == {"index": None, "values": [["'=cmd()", "-5"]]}


# Calendars.


@pytest.mark.parametrize(
    "times, google, outlook",
    [
        (
            {"start": "2030-01-06"},
            ({"date": "2030-01-06"}, {"date": "2030-01-07"}),
            ("2030-01-06T00:00:00", "2030-01-07T00:00:00", True),
        ),
        (
            {"start": "2030-01-06", "end": "2030-01-08"},
            ({"date": "2030-01-06"}, {"date": "2030-01-09"}),
            ("2030-01-06T00:00:00", "2030-01-09T00:00:00", True),
        ),
        (
            {"start": "2030-01-06T09:30:00+03:00"},
            ({"dateTime": "2030-01-06T06:30:00+00:00"}, {"dateTime": "2030-01-06T07:30:00+00:00"}),
            ("2030-01-06T06:30:00", "2030-01-06T07:30:00", False),
        ),
    ],
)
def test_an_event(office, sara, net, apps, times, google, outlook):
    net.on("www.googleapis.com", {"id": "g1", "htmlLink": "https://calendar.google.com/x"})
    net.on(GRAPH, {"id": "o1", "webLink": "https://outlook.office.com/x"})
    given = {"title": "Visit", "people": [{"person": str(office.lina.id)}], "text": "Hall 2", **times}
    made = run(
        sara,
        office.web,
        node("n2", "google_event", connection=str(signed_in(sara).id), calendar="a@b.example", **given),
        node("n3", "outlook_event", connection=str(signed_in(sara, "microsoft").id), **given),
    )
    assert output(made, "n2") == {"id": "g1", "url": "https://calendar.google.com/x"}, made.error
    assert output(made, "n3") == {"id": "o1", "url": "https://outlook.office.com/x"}, made.error
    one, two = net.calls
    assert one.path == "/calendar/v3/calendars/a%40b.example/events" and two.path == "/v1.0/me/events"
    assert (one.json["start"], one.json["end"]) == google and one.json["attendees"] == [{"email": office.lina.email}]
    assert (two.json["start"]["dateTime"], two.json["end"]["dateTime"], two.json["isAllDay"]) == outlook
    assert two.json["attendees"][0]["emailAddress"] == {"address": office.lina.email}


def test_an_event_that_ends_before_it_starts(office, sara, net, apps):
    given = {"title": "a", "start": "2030-01-06", "end": "2030-01-05", "connection": str(signed_in(sara).id)}
    assert error(run(sara, office.web, node("n2", "google_event", **given))) == "ends_before_start" and not net.calls


# What an admin does not allow.


def test_calls_that_an_admin_does_not_allow(office, sara, net):
    net.on("api.example.com", "ok")
    call = caller(sara)
    rule = flow(sara, office.web, START, node("n2", "http", url="https://api.example.com/"))

    def told():
        steps = call("GET", f"automation/catalogue/?project={office.web.id}").json()["steps"]
        return {step["kind"]: step["why"] and step["why"]["code"] for step in steps if not step["available"]}

    before = told()
    OrgSettings.objects.update(automation_web=False)
    named = {"http", "slack_message", "teams_message", "sheets_append", "sheets_update", "sheets_read"}
    named |= {"excel_append", "excel_read", "google_event", "outlook_event"}
    assert {kind for kind, why in told().items() if why == "not_allowed_here"} - before.keys() == named
    [problem] = call("GET", f"{ROOT}{rule.id}/").json()["problems"]
    assert problem["code"] == "not_allowed_here" and "admin" in problem["message"]
    assert refusal(call("POST", f"{ROOT}{rule.id}/publish/", seen(rule))) == (400, "has_problems")
    assert error(start(rule)) == "not_allowed_here" and not net.calls


def test_emails_to_the_outside_that_an_admin_does_not_allow(office, sara, monkeypatch):
    monkeypatch.setattr(email_rules, "state", lambda kind: None)
    mail = {"subject": "Hello", "text": "a"}
    rule = flow(sara, office.web, START, node("n2", "send_email", to=["out@elsewhere.example.org"], **mail))
    inside = flow(sara, office.web, START, node("n2", "send_email", to=[office.lina.email], **mail))
    assert start(rule).status == start(inside).status == "done"
    OrgSettings.objects.update(automation_email_outside=False)
    assert error(start(rule)) == "not_allowed_here" and start(inside).status == "done"
    [problem] = caller(sara)("GET", f"{ROOT}{rule.id}/").json()["problems"]
    assert problem["code"] == "not_allowed_here"


# Trying out.


def test_a_preview_calls_nobody(office, sara, net, apps):
    shop, google = str(own(sara).id), str(signed_in(sara).id)
    steps = (
        node("n2", "http", method="POST", url="https://api.example.com/", connection=shop, body="text", text="a"),
        node("n3", "sheets_append", connection=google, file=FILE, sheet="A", cells=[{"column": "a", "value": "b"}]),
        node("n4", "slack_message", connection=str(hook(sara, "slack", HOOK).id), text="a"),
    )
    made = try_out(sara, draft(sara, office.web, START, *steps), trigger="n1", preview=True)
    assert made.status == "done", made.error
    assert [output(made, id)["_preview"] for id in ("n2", "n3", "n4")] == [True] * 3 and not net.calls
    assert "MARKER" not in json.dumps([output(made, id) for id in ("n2", "n3", "n4")])


def test_a_connection_without_its_secret_stops_the_step(office, sara, net):
    row = own(sara)
    rule = flow(sara, office.web, START, node("n2", "http", url="https://api.example.com/", connection=str(row.id)))
    Connection.objects.filter(id=row.id).update(secret="", state="needs_secret")
    assert error(start(rule)) == "connection_needs_secret" and not net.calls
