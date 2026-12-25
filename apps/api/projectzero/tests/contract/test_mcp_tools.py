# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""What each tool for agents does, asked as an agent asks."""

import json
import logging
import re
from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.core import zones
from projectzero.core.models import OrgSettings
from projectzero.items.effort_models import Effort
from projectzero.mcp.names import Names
from projectzero.mcp.server import Server
from projectzero.mcp.tools import requests
from projectzero.org.models import Token
from projectzero.proj.time_models import TimeEntry
from projectzero.req import queues
from projectzero.req.content import comments
from projectzero.req.models import Request
from projectzero.tests.agent import agent
from projectzero.tests.desk import ask_approval, desk, person, send, staff, step  # noqa: F401
from projectzero.tests.give import give
from projectzero.tests.office import make_project, office  # noqa: F401
from plane.db.models import (
    Cycle,
    Issue,
    IssueComment,
    IssueLink,
    Label,
    Module,
    Page,
    Project,
    ProjectPage,
    State,
    User,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db(transaction=True), pytest.mark.feature("access")]


@pytest.fixture
def call(office):
    """Sara's agent, with everything that Sara may do."""
    return agent(office.sara)


@pytest.fixture
def banner(office):
    web = office.web
    Label.objects.create(project=web, workspace=office.workspace, name="Print")
    Module.objects.create(project=web, workspace=office.workspace, name="Fair")
    Project.objects.filter(id=web.id).update(module_view=True, cycle_view=True)
    return Issue.objects.create(
        project=web, name="Banner", state=web.states["unstarted"], description_html="<p>For the <b>fair</b></p>"
    )


def ref(item):
    return f"WEB-{item.sequence_id}"


# Who am I


def test_an_agent_learns_who_it_is_and_what_it_may_do(call, office):
    me = call("read", ref="me")
    assert me["areas"]["work"] == "write" and "limited_to" not in me
    assert "work_item" in me["tools"]["create"]
    assert me["content"]["account"] == "Sara" and me["content"]["token"] == "Reports"
    assert me["content"]["projects"] == [{"ref": "WEB", "name": "Website relaunch"}]


# Work items


def test_a_work_item_from_beginning_to_end(call, office, banner):
    due = zones.today() + timedelta(days=9)
    fields = {
        "status": "in progress",
        "priority": "high",
        "assignees": ["Lina", "me"],
        "labels": "print",
        "modules": ["Fair"],
        "due": due.isoformat(),
        "parent": ref(banner),
        "estimate_minutes": 90,
    }
    made = call("create", kind="work_item", in_="website relaunch", title="Flyer", text="# Size\n\n- A5", fields=fields)
    row = made["content"]
    item = Issue.objects.get(name="Flyer")
    assert row == {
        "ref": ref(item),
        "title": "Flyer",
        "status": "In Progress",
        "priority": "high",
        "assignees": ["Lina", "Sara"],
        "due": due.isoformat(),
    } | {"assignees": row["assignees"]}
    assert sorted(row["assignees"]) == ["Lina", "Sara"]
    assert (item.created_by, item.parent_id) == (office.sara, banner.id)

    read = call("read", ref=ref(item).lower())["content"]
    assert (read["text"], read["labels"], read["modules"]) == ("# Size\n\n- A5", ["Print"], ["Fair"])
    assert (read["estimate_minutes"], read["project"]) == (90, "Website relaunch")
    assert [one["ref"] for one in call("read", ref=ref(banner))["content"]["sub_items"]] == [ref(item)]

    # What is left out stays, and null empties.
    changed = call("change", ref=ref(item), title="Flyers", fields={"due": None, "assignees": [], "modules": []})
    assert changed["content"] == {"ref": ref(item), "title": "Flyers", "status": "In Progress", "priority": "high"}
    after = call("read", ref=ref(item))["content"]
    assert after["text"] == "# Size\n\n- A5" and "modules" not in after
    assert Effort.objects.get(issue_id=item.id).minutes == 90

    assert call("comment", ref=ref(item), text="Sent to **Lina**")["done"]
    [comment] = IssueComment.objects.filter(issue=item)
    assert (comment.actor, comment.comment_html) == (office.sara, "<p>Sent to <strong>Lina</strong></p>")
    [read] = call("read", ref=ref(item))["content"]["comments"]
    assert (read["by"], read["text"]) == ("Sara", "Sent to **Lina**")


def test_a_comment_mentions_whom_it_names(call, office, banner):
    adam = office.adam
    said = call("comment", ref=ref(banner), text="@adam and @Nobody: see `@Adam`, or ask adam@example.com")
    assert said["content"]["mentioned"] == ["Adam"] and said["content"]["not_mentioned"] == ["@Nobody"]
    assert "whole name" in said["next"]
    [comment] = IssueComment.objects.filter(issue=banner)
    assert comments.mentioned(comment.comment_html) == {adam.id}
    assert "<code>@Adam</code>" in comment.comment_html and "adam@example.com" in comment.comment_html
    said = call("comment", ref=ref(banner), text=f"@person:{adam.id} once more")
    assert said["content"]["mentioned"] == ["Adam"] and "next" not in said


def test_the_same_change_twice_is_one(call, office, banner):
    cycle = Cycle.objects.create(project=office.web, workspace=office.workspace, name="Week 1", owned_by=office.sara)
    fields = {"status": "Done", "cycle": "Week 1", "modules": "Fair", "assignees": "Adam"}
    first, second = (call("change", ref=ref(banner), fields=fields) for _ in range(2))
    assert first == second
    assert Issue.objects.get(id=banner.id).issue_cycle.filter(deleted_at=None).get().cycle_id == cycle.id
    call("change", ref=ref(banner), fields={"cycle": None})
    assert not Issue.objects.get(id=banner.id).issue_cycle.filter(deleted_at=None).exists()
    assert Cycle.objects.filter(id=cycle.id).exists()


def test_work_items_are_found_by_what_people_say(call, office, banner):
    web, today = office.web, zones.today()
    for number in range(27):
        Issue.objects.create(project=web, name=f"Card {number}", state=web.states["completed"])
    Issue.objects.filter(id=banner.id).update(target_date=today)

    def found(**given):
        return [row["ref"] for row in call("find", kind="work_item", **given)["content"]]

    first = call("find", kind="work_item", in_="WEB")
    assert (len(first["content"]), first["total"]) == (25, 28)
    assert "page=2" in first["next"]
    last = call("find", kind="work_item", in_="WEB", page=2)
    assert len(last["content"]) == 3 and "next" not in last

    assert found(status="open") == found(status="Todo", in_="WEB") == found(text="banner") == [ref(banner)]
    assert found(from_=today.isoformat(), to=today.isoformat()) == [ref(banner)]
    assert found(status="open", person="Lina") == []
    assert len(found(status="completed", in_="Website")) == 25


def test_the_text_of_a_work_item_comes_in_pages(call, banner):
    Issue.objects.filter(id=banner.id).update(description_html=f"<p>{'word ' * 4000}end</p>")
    first = call("read", ref=ref(banner))
    assert len(first["content"]["text"]) == 8_000 and "page=2" in first["next"]
    last = call("read", ref=ref(banner), page=3)
    assert last["content"]["text"].endswith("end") and "next" not in last


def test_errors_say_what_to_do(call, office, banner):
    def refused(name, **given):
        said = call.refused(name, **given)
        return f"{said['error']} {said.get('next', '')} {said.get('content', '')}"

    assert "find" in refused("read", ref="WEB-999")
    assert refused("read", ref="WEB-999") == refused("read", ref="FIN-1")
    assert "ref is missing" in refused("read")
    assert "one of: " in refused("find", kind="planet")
    assert "kind is missing" in refused("read", ref="Banner")
    assert "title is missing" in refused("create", kind="work_item", in_="WEB")
    assert "Todo" in refused("change", ref=ref(banner), fields={"status": "Nowhere"})
    assert "'status', 'priority'" in refused("change", ref=ref(banner), fields={"colour": "red"})
    assert "urgent, high" in refused("change", ref=ref(banner), fields={"priority": "very high"})
    assert "Lina" in refused("change", ref=ref(banner), fields={"assignees": ["Nobody"]})
    assert "due must be a day" in refused("change", ref=ref(banner), fields={"due": "soon"})
    today = zones.today()
    turned = {"start": today.isoformat(), "due": (today - timedelta(days=3)).isoformat()}
    assert "reason is in content" in refused("change", ref=ref(banner), fields=turned)
    assert "own parent" in refused("change", ref=ref(banner), fields={"parent": ref(banner)})
    assert "There is no parameter" in refused("comment", ref=ref(banner), text="a", loud=True)


def test_a_change_happens_as_a_whole_or_not_at_all(call, banner):
    call.refused("change", ref=ref(banner), title="Flag", fields={"modules": "Nowhere"})
    assert Issue.objects.get(id=banner.id).name == "Banner"


def test_a_change_never_goes_by_a_part_of_a_name(call, office, banner, make_user):
    ali = make_user("k@office.example.com", display_name="Khalid Ali")
    give(ali, "editor", {"project": office.web.id})
    label = Label.objects.create(project=office.web, workspace=office.workspace, name="Printed")
    Project.objects.filter(id=office.web.id).update(archived_at=timezone.now())
    other = make_project(office.workspace, "Website archive", "WEB2")
    give(office.sara, "editor", {"project": other.id})
    # The project that was meant is in the archive, and the other one only begins like it.
    refused = call.refused("create", kind="work_item", in_="WEB", title="Flyer")
    assert "nothing was changed" in refused["error"]
    assert refused["content"]["choices"] == [{"name": "Website archive", "ref": "WEB2"}]
    assert not Issue.objects.filter(name="Flyer").exists()

    Project.objects.filter(id=office.web.id).update(archived_at=None)
    for fields, choice in (
        ({"assignees": ["Ali"]}, {"name": "Khalid Ali", "ref": f"person:{ali.id}"}),
        ({"labels": ["Printe"]}, {"name": "Printed", "ref": f"label:{label.id}"}),
    ):
        refused = call.refused("change", ref=ref(banner), fields=fields)
        assert refused["content"]["choices"] == [choice]
        # The reference in the choices is what the next call takes.
        call("change", ref=ref(banner), fields={name: [choice["ref"]] for name in fields})
    read = call("read", ref=ref(banner))["content"]
    assert (read["assignees"], read["labels"]) == (["Khalid Ali"], ["Printed"])
    # To look, a part is enough.
    assert [row["ref"] for row in call("find", kind="work_item", person="ali")["content"]] == [ref(banner)]


def test_two_people_of_one_name_can_be_told_apart(call, office, banner, make_user):
    twins = [make_user(f"noor{number}@office.example.com", display_name="Noor") for number in (1, 2)]
    for one in twins:
        give(one, "editor", {"project": office.web.id})
    refused = call.refused("change", ref=ref(banner), fields={"assignees": "Noor"})
    choices = [one["ref"] for one in refused["content"]["choices"]]
    assert sorted(choices) == sorted(f"person:{one.id}" for one in twins) and "more than one" in refused["error"]
    call("change", ref=ref(banner), fields={"assignees": choices[0]})
    assert [f"person:{one.id}" for one in Issue.objects.get(id=banner.id).assignees.all()] == [choices[0]]


def test_the_same_call_twice_adds_one(call, office, banner):
    asked = {"kind": "work_item", "in_": "WEB", "title": "Flyer"}
    made = call("create", **asked)["content"]
    second = call("create", **asked)
    assert second["content"] == {"ref": made["ref"]}
    assert "nothing was added" in second["done"] and "again=true" in second["next"]
    assert Issue.objects.filter(name="Flyer").count() == 1
    assert call("create", **asked, again=True)["content"]["ref"] != made["ref"]
    assert Issue.objects.filter(name="Flyer").count() == 2

    for _ in range(2):
        call("comment", ref=ref(banner), text="Seen")
    assert IssueComment.objects.filter(issue=banner).count() == 1
    call("comment", ref=ref(banner), text="Seen", again=True)
    assert IssueComment.objects.filter(issue=banner).count() == 2

    day = zones.today(office.sara) + timedelta(days=2)
    meeting = {"kind": "meeting", "title": "Talk", "fields": {"starts": f"{day}T10:00", "ends": f"{day}T10:30"}}
    assert call("create", **meeting)["content"]["ref"] == call("create", **meeting)["content"]["ref"]
    assert call("find", kind="meeting")["total"] == 1

    # What was refused may come again.
    wrong = {"kind": "work_item", "in_": "WEB", "title": "Poster", "fields": {"labels": "Big"}}
    call.refused("create", **wrong)
    Label.objects.create(project=office.web, workspace=office.workspace, name="Big")
    call("create", **wrong)
    assert Issue.objects.filter(name="Poster").count() == 1


@pytest.mark.parametrize(
    ("html", "word"),
    [
        ("<p>a</p><image-component src='x'></image-component>", "pictures"),
        ("<table><tr><td>a</td></tr></table>", "pictures"),
        ('<p>Ask <mention-component entity_identifier="7"></mention-component></p>', "mentions"),
        (f"<p>{'word ' * 4000}</p>", "3 pages"),
    ],
)
def test_a_new_text_takes_nothing_away_by_accident(call, office, banner, html, word):
    page = Page.objects.create(workspace=office.workspace, name="Plan", owned_by=office.sara, description_html=html)
    ProjectPage.objects.create(workspace=office.workspace, project=office.web, page=page)
    Issue.objects.filter(id=banner.id).update(description_html=html)
    for one, row in ((ref(banner), banner), (f"doc:WEB/{page.id}", page)):
        refused = call.refused("change", ref=one, text="Short")
        assert word in refused["error"] and "replace_all" in refused["next"]
        row.refresh_from_db()
        assert row.description_html == html
        call("change", ref=one, text="Short", fields={"replace_all": True})
        row.refresh_from_db()
        assert row.description_html == "<p>Short</p>"


def test_every_fault_is_an_answer(call, office, banner, monkeypatch, caplog):
    arabic = ref(banner).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    assert call("read", ref=arabic)["content"]["title"] == "Banner"
    refused = call.refused("change", ref="IT-1", kind="request", fields={"action": ["send"]})
    assert "action must be of the type string" in refused["error"]

    def broken(*given):
        raise RuntimeError("Broken")

    monkeypatch.setattr(Names, "item", broken)
    assert "The server failed" in call.refused("read", ref=ref(banner))["error"]
    monkeypatch.setattr(Server, "tools", broken)
    answer = call.ask("tools/list")
    assert (answer.status_code, answer.json()["id"], answer.json()["error"]["code"]) == (500, 7, -32603)
    assert "Broken" not in answer.content.decode()
    assert [str(record.exc_info[1]) for record in caplog.records if record.exc_info] == ["Broken", "Broken"]


def test_every_call_inside_leaves_a_line_without_what_was_asked(call, office, banner, caplog):
    logger = logging.getLogger("plane.api.request")
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, logger="plane.api.request"):
            call("call_api", method="GET", path="projects/WEB/states", query={"search": "secret"})
            call("comment", ref=ref(banner), text="secret")
    finally:
        logger.removeHandler(caplog.handler)
    lines = [record.getMessage() for record in caplog.records]
    base = f"/api/v1/projects/{office.web.id}"
    assert f"GET {base}/states 200 (inside)" in lines
    assert f"POST {base}/work-items/{banner.id}/comments 201 (inside)" in lines
    assert "secret" not in str(lines)


# Projects and docs


def test_projects(call, office, banner):
    assert call("find", kind="project", text="web")["content"] == [{"ref": "WEB", "name": "Website relaunch"}]
    read = call("read", ref="WEB", kind="project")["content"]
    assert [one["name"] for one in read["statuses"]] == ["Backlog", "Todo", "In Progress", "Done", "Cancelled"]
    assert (read["labels"], read["modules"]) == (["Print"], ["Fair"])
    assert {one["name"] for one in read["members"]} == {"Sara", "Lina", "Adam", "Vera"}
    [figures] = call("report", kind="project")["content"]
    assert (figures["ref"], figures["done"], figures["total"]) == ("WEB", 0, 1)

    give(office.sara, "manager", {"project": office.web.id})
    call("change", ref="WEB", kind="project", text="The new site", fields={"health": "at_risk", "reason": "Late boxes"})
    assert Project.objects.get(id=office.web.id).description == "The new site"
    assert call("report", kind="project", in_="WEB")["content"][0]["health"] == "at_risk"


def test_docs(call, office):
    made = call("create", kind="doc", in_="WEB", title="Plan", text="# Plan\n\nFirst **this**")["content"]
    page = Page.objects.get(name="Plan")
    assert made["ref"] == f"doc:WEB/{page.id}"
    assert call("find", kind="doc", in_="WEB")["content"][0]["ref"] == made["ref"]
    assert call("read", ref=made["ref"])["content"]["text"] == "# Plan\n\nFirst **this**"
    assert call("read", ref="plan", kind="doc")["content"]["text"] == "# Plan\n\nFirst **this**"
    call("change", ref=made["ref"], title="Plan B", text="Second")
    page.refresh_from_db()
    assert (page.name, page.description_html) == ("Plan B", "<p>Second</p>")

    # A picture cannot be written as Markdown, so it is not taken away by accident.
    Page.objects.filter(id=page.id).update(description_html="<p>a</p><image-component src='x'></image-component>")
    assert "replace_all" in str(call.refused("change", ref=made["ref"], text="Third"))
    call("change", ref=made["ref"], text="Third", fields={"replace_all": True})
    assert Page.objects.get(id=page.id).description_html == "<p>Third</p>"

    second = call("create", kind="doc", in_="WEB", title="Plan B")["content"]
    refused = call.refused("change", ref="Plan B", kind="doc", title="Plan C")
    assert {one["ref"] for one in refused["content"]["choices"]} == {made["ref"], second["ref"]}


# Requests and approvals


def test_a_request_is_a_draft_until_it_is_sent(desk):
    call = agent(desk.sara)
    form = call("read", ref="New laptop", kind="request_type")["content"]
    assert "Model" in str(form)
    fields = {"Model": "T14", "My manager agrees": True, "Screen": "15 inch"}
    made = call("create", kind="request", in_="New laptop", title="For Lina", fields=fields)
    request = Request.objects.system("test").get()
    assert request.submitted_at is None and "send" in made["next"]
    call("change", ref=made["content"]["ref"], fields={"action": "send"})
    request.refresh_from_db()
    assert request.submitted_at
    [row] = call("find", kind="request")["content"]
    read = call("read", ref=row["ref"])["content"]
    assert read["title"] == "For Lina" and "T14" in str(read)
    call("comment", ref=row["ref"], text="It is urgent")
    assert "It is urgent" in str(call("read", ref=row["ref"]))
    assert call("comment", ref=row["ref"], text="Ask @Nobody")["content"]["not_mentioned"] == ["@Nobody"]


def test_approvals_are_found_and_decided(desk, staff):
    request = ask_approval(desk, step("Manager", person(staff["Lina"])))
    call = agent(staff["Lina"])
    [row] = call("find", kind="approval")["content"]
    assert "decision" in call.refused("change", ref=row["ref"], fields={"decision": "perhaps"})["error"]
    call("change", ref=row["ref"], fields={"decision": "approve", "comment": "Yes"})
    assert call("find", kind="approval")["content"] == []
    assert "Yes" in str(agent(desk.sara)("read", ref=queues.number(request.issue)))


def test_an_approval_is_never_decided_for_another(desk, staff):
    """The same call again, after an answer that got lost."""
    first, other = (ask_approval(desk, step("Manager", person(staff["Lina"]))) for _ in range(2))
    number = queues.number(first.issue)
    # The number of the other begins like that of the first, and its title has it.
    Issue.objects.filter(id=other.issue_id).update(sequence_id=int(f"{first.issue.sequence_id}4"), name=f"As {number}")
    call = agent(staff["Lina"])
    asked = {"ref": number, "kind": "approval", "fields": {"decision": "approve"}}
    assert call("change", **asked)["content"]["request"]["ref"] == number
    assert "Nothing waits" in call.refused("change", **asked)["error"]
    assert "Nothing waits" not in call.refused("change", **{**asked, "ref": f"As {number}"})["error"]
    [row] = call("find", kind="approval")["content"]
    assert row["request"] == f"{number}4"
    call("change", **{**asked, "ref": row["request"]})
    assert call("find", kind="approval")["content"] == []


def test_requests_are_looked_through_in_pages(desk, monkeypatch):
    monkeypatch.setattr(requests, "PAGE", 2)
    monkeypatch.setattr(requests, "COMMENTS", 1)
    for number in range(3):
        send(desk.sara, desk.laptop, title=f"Laptop {number}")
    call = agent(desk.sara)
    first, last = (call("find", kind="request", text="laptop", page=page) for page in (1, 2))
    assert (len(first["content"]), len(last["content"]), first["total"]) == (2, 1, 3)
    assert "page=2" in first["next"] and "next" not in last
    assert "in = to_resolve" in call.refused("find", kind="request", status="late")["next"]
    assert agent(desk.omar)("find", kind="request", in_="to_resolve", status="late")["total"] == 0

    [row] = last["content"]
    for text in ("One", "Two"):
        call("comment", ref=row["ref"], text=text)
    read = call("read", ref=row["ref"])
    assert [one["text"] for one in read["content"]["comments"]] == ["Two"] and "newest 1 of 2" in read["next"]


def test_the_names_of_questions_stand_in_content(desk):
    refused = agent(desk.sara).refused("create", kind="request", in_="New laptop", title="A", fields={"Colour": "red"})
    assert refused["content"]["unknown"] == ["Colour"] and "Model" in refused["content"]["fields"]
    assert "Model" not in f"{refused['error']} {refused['next']}"


# Forms, time, meetings, dashboards, people


def test_forms(call):
    questions = [
        {"type": "choice", "title": "Where", "required": True, "options": ["Sea", "City"]},
        {"type": "long_text", "title": "Why"},
    ]
    made = call("create", kind="form", title="Lunch", text="Where to go", fields={"questions": questions})["content"]
    read = call("read", ref=made["ref"])["content"]
    assert (read["name"], len(read["questions"])) == ("Lunch", 2)
    for fields in ({"publish": "true"}, {"publish": False}, {"open": "true"}, {"open": None}, {"questions": []}):
        call.refused("change", ref="Lunch", kind="form", fields=fields)
    assert call("read", ref=made["ref"])["content"]["state"] == "draft"
    call("change", ref="Lunch", kind="form", fields={"publish": True})
    assert call("read", ref=made["ref"])["content"]["state"] == "open"
    assert call("change", ref="Lunch", kind="form", fields={"open": False})["content"]["state"] != "open"
    assert call("find", kind="form", text="lun")["content"][0]["ref"] == made["ref"]
    call("create", kind="form", title="إستبيان")
    assert [row["name"] for row in call("find", kind="form", text="استبيان")["content"]] == ["إستبيان"]
    assert call("report", kind="form", in_="Lunch")
    assert call("find", kind="form_answer", in_="Lunch")["total"] == 0


def test_time(call, office, banner):
    Project.objects.filter(id=office.web.id).update(is_time_tracking_enabled=True)
    made = call("create", kind="time_entry", in_=ref(banner), text="Calls", fields={"minutes": 30})["content"]
    entry = TimeEntry.objects.get()
    assert (entry.minutes, entry.user_id, entry.entry_date) == (30, office.sara.id, zones.today(office.sara))
    # In these two zones it is never the same day.
    OrgSettings.objects.update(timezone="Pacific/Pago_Pago")
    User.objects.filter(id=office.sara.id).update(user_timezone="Pacific/Kiritimati")
    office.sara.refresh_from_db()
    asked = {"kind": "time_entry", "in_": ref(banner), "text": "Late", "fields": {"minutes": 5}}
    assert call("create", **asked)["content"]["date"] == zones.today(office.sara).isoformat()
    TimeEntry.objects.filter(minutes=5).delete()
    TimeEntry.objects.update(entry_date=zones.today(office.sara))
    call("change", ref=made["ref"], fields={"minutes": 45})
    found = call("find", kind="time_entry", in_=ref(banner))
    assert (found["total_minutes"], found["content"][0]["note"]) == (45, "Calls")
    week = call("report", kind="time")
    assert (week["total_minutes"], week["content"][0]["ref"]) == (45, ref(banner))


def test_meetings(call, office):
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    day = zones.today(office.sara) + timedelta(days=2)
    times = {"starts": f"{day}T10:00", "ends": f"{day}T10:30"}
    made = call("create", kind="meeting", title="Talk", fields={**times, "attendees": ["Lina"]})["content"]
    assert (made["attendees"], made["host"]) == (["Lina Mansour"], "Sara Mansour")
    assert (made["starts"], made["ends"]) == (f"{day}T10:00+03:00", f"{day}T10:30+03:00")
    call("change", ref="Talk", kind="meeting", fields={"place": "Room 2"})
    [row] = call("find", kind="meeting")["content"]
    assert (row["place"], row["attendees"], row["starts"]) == ("Room 2", ["Lina Mansour"], made["starts"])
    assert call("read", ref=made["ref"])["content"]["title"] == "Talk"


def test_dashboards(call):
    made = call("create", kind="dashboard", title="Mine")["content"]
    call("change", ref="Mine", kind="dashboard", title="لوحتي", text="About us")
    read = call("read", ref=made["ref"])["content"]
    assert (read["name"], read["about"]) == ("Mine", "About us")
    assert call("report", kind="dashboard", in_=made["ref"])["total"] == 0


def test_people(call, office, desk):
    assert "Lina" in str(call("find", kind="person", text="lin"))
    assert {row["name"] for row in call("find", kind="person", in_="WEB")["content"]} == {
        "Sara",
        "Lina",
        "Adam",
        "Vera",
    }
    assert [row["ref"] for row in agent(desk.mona)("find", kind="department")["content"]] == ["IT"]


# Everything else


def test_what_no_tool_covers_is_looked_up_and_called(call, office, banner):
    give(office.sara, "manager", {"project": office.web.id})
    [found] = [
        one
        for one in call("look_up_api", words="delete a work item")["addresses"]
        if one["method"] == "DELETE" and re.fullmatch(r"projects/{\w+}/work-items/{\w+}", one["path"])
    ]
    assert found["about"] == "Deletes a work item."
    IssueLink.objects.create(project=office.web, issue=banner, title="Site", url="https://example.com")
    links = call("call_api", method="GET", path=f"/api/v1/projects/WEB/work-items/{ref(banner)}/links")
    assert (links["status"], links["content"]["results"][0]["title"]) == (200, "Site")

    states = call("call_api", method="GET", path="projects/WEB/states", query={"limit": 2})["content"]
    assert (len(states["results"]), states["total_count"]) == (2, 5)
    rest = call("call_api", method="GET", path=f"projects/WEB/states?cursor={states['next_cursor']}")["content"]
    # The cursor knows how many rows a page had, so that none is left out or comes twice.
    assert len(rest["results"]) == 2
    assert not {row["id"] for row in rest["results"]} & {row["id"] for row in states["results"]}

    made = call("call_api", method="POST", path="projects/WEB/labels", body={"name": "Hot"})
    assert made["content"]["name"] == "Hot" and Label.objects.filter(name="Hot").exists()

    asked = {"method": "DELETE", "path": f"projects/WEB/work-items/{ref(banner)}"}
    refused = call.refused("call_api", **asked)
    assert "Deletes a work item." in refused["error"] and "agreed=true" in refused["next"]
    assert Issue.objects.filter(id=banner.id).exists()
    gone = call("call_api", **asked, agreed=True)
    assert gone["status"] in (200, 204)
    assert not Issue.objects.filter(id=banner.id).exists()


def test_a_wrong_address_leads_to_the_right_one(call):
    assert "look_up_api" in call.refused("call_api", method="GET", path="nothing")["next"]
    assert "placeholder" in call.refused("call_api", method="GET", path="projects/{project_id}/states")["error"]
    assert "It takes GET" in call.refused("call_api", method="DELETE", path="tree")["error"]
    # Closed and missing are the same, and neither sends the agent to look for the address that it had.
    closed, missing = (call.refused("call_api", method="GET", path=f"projects/{code}/states") for code in ("FIN", "NO"))
    assert closed == missing and "no such project" in closed["error"]
    assert closed["content"]["choices"] == [{"name": "Website relaunch", "ref": "WEB"}]
    assert "results" in call("call_api", method="GET", path="projects/overview")["content"]
    assert call("look_up_api", words="zzzz")["addresses"] == []
    for path in ("mcp", "../pz/me", "../mcp", "//me", "projects/WEB/../../me", "api/pz/me"):
        assert "error" in call.refused("call_api", method="POST", path=path), path


def _pages(call, path, **query):
    """All rows, page after page, as an agent follows them."""
    rows, cursor = [], None
    for _ in range(100):
        text, is_error = call.text("call_api", {"method": "GET", "path": path, "query": {**query, "cursor": cursor}})
        said = json.loads(text)
        assert not is_error and len(text) <= 30_000 and "cut" not in said
        rows += said["content"]["results"]
        cursor = said["content"]["next_cursor"]
        if not cursor:
            return rows
    raise AssertionError("The pages have no end")


@pytest.mark.parametrize("limit", [{}, {"limit": 100}])
def test_long_lists_come_whole_page_by_page(call, office, limit):
    """Lists that Plane pages by itself and lists that are cut here."""
    web = office.web
    for number in range(45):
        Issue.objects.create(project=web, name=f"{number} {'long ' * 45}", state=web.states["unstarted"])
        State.objects.create(
            project=web, workspace=office.workspace, name=f"State {number}", group="started", description="long " * 300
        )
    items = [row["id"] for row in _pages(call, "projects/WEB/work-items", **limit)]
    assert len(items) == len(set(items)) == 45
    states = [row["id"] for row in _pages(call, "projects/WEB/states", **limit)]
    assert len(states) == len(set(states)) == State.objects.filter(project=web).count()


def test_what_deletes_with_another_method_asks_first(call, office):
    path = "requests/11111111-1111-4111-8111-111111111111/deletion"
    assert "This deletes something" in call.refused("call_api", method="POST", path=path)["error"]
    # To keep it is no deletion, whatever its method.
    assert "Not found" in call.refused("call_api", method="DELETE", path=path)["error"]
    assert "Not found" in call.refused("call_api", method="POST", path=path, agreed=True)["error"]


def test_no_tool_but_the_last_deletes_anything(call, office, banner):
    """Each of them, with what an agent might try."""
    page = Page.objects.create(workspace=office.workspace, name="Plan", owned_by=office.sara)
    ProjectPage.objects.create(workspace=office.workspace, project=office.web, page=page)
    for name in ("change", "comment"):
        for fields in (
            {"deleted": True},
            {"action": "delete"},
            {"deleted_at": "2026-01-01"},
            {"archived_at": "2026-01-01"},
        ):
            given = {"fields": fields} if name == "change" else {"text": "delete", **fields}
            call.refused(name, ref=ref(banner), **given)
            call.refused(name, ref="Plan", kind="doc", **given)
    assert Issue.objects.filter(id=banner.id).exists() and Page.objects.filter(id=page.id, archived_at=None).exists()
    assert Token.objects.filter(revoked_at=None).exists()


def test_who_sees_nothing_learns_nothing(office, banner, make_user):
    omar = make_user("omar@office.example.com", display_name="Omar")
    give(omar, "reader", {"project": office.finance.id})
    call = agent(omar)
    assert [row["ref"] for row in call("find", kind="project")["content"]] == ["FIN"]
    assert call("find", kind="work_item")["content"] == []
    assert (
        call.refused("read", ref=ref(banner))
        == call.refused("read", ref="WEB-999")
        == call.refused("read", ref="XYZ-1")
    )
