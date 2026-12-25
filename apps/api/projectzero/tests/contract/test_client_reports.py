# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""PDF reports, the overview of projects and the notices about budgets. The live server is replaced by a stand-in."""

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from django.test import Client as WebClient

from projectzero.core import jobs
from projectzero.core.errors import PzError
from projectzero.core.job_models import Job
from projectzero.ins import dashboard_pdf
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.items.field_models import ItemType
from projectzero.proj import budget_notices, reports
from projectzero.proj.budget_models import Budget, Expense
from projectzero.proj.client_models import Client, ClientProject
from projectzero.proj.report_models import Report
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from projectzero.tests.office import make_project
from projectzero.tests.tokens import program
from plane.db.models import FileAsset, Issue, IssueAssignee, IssueType, Module, ModuleIssue, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

PDF = b"%PDF-1.7 a report"
TODAY = date.today()


def day(after):
    return TODAY + timedelta(days=after)


@pytest.fixture
def drawn(monkeypatch):
    """Every model that would have been drawn."""
    models = []

    def render(model):
        json.dumps(model)
        models.append(model)
        return PDF

    monkeypatch.setattr(dashboard_pdf, "render", render)
    return models


@pytest.fixture
def web(workspace, make_user):
    """Mona manages the website, Sara edits it and Lina has nothing to do with it. Amal manages it without its money."""
    project = make_project(workspace, "Website", "WEB")
    mona, sara, lina = (
        make_user(f"{name.lower()}@office.example", display_name=name) for name in ("Mona", "Sara", "Lina")
    )
    give(mona, "manager", {"project": project.id})
    give(sara, "editor", {"project": project.id})
    kind = IssueType.objects.create(workspace=workspace, name="Milestone")
    ItemType.objects.create(issue_type=kind, category="task", is_milestone=True, project=project, name_en="Milestone")
    states = project.states

    def task(name, state="started", **more):
        return Issue.objects.create(project=project, name=name, state=states[state], **more)

    items = SimpleNamespace(
        launch=task("Launch", type=kind, target_date=day(40)),
        home=task("Home page", "completed", start_date=day(-20), target_date=day(-5)),
        form=task("Contact form", start_date=day(-3), target_date=day(4)),
        idea=task("Old idea", "cancelled", target_date=day(-30)),
        plain=task("Write the texts"),
    )
    IssueAssignee.objects.create(issue=items.form, assignee=sara, project=project, workspace=workspace)
    design = Module.objects.create(project=project, name="Design")
    ModuleIssue.objects.create(module=design, issue=items.home, project=project)
    client = Client.objects.create(name="Northwind")
    ClientProject.objects.create(client=client, project=project)
    return SimpleNamespace(project=project, mona=mona, sara=sara, lina=lina, items=items, client=client, task=task)


def options(kind="plan", **more):
    sections = ["summary", "milestones", "timeline", "tasks"]
    if kind == "progress":
        sections = ["status", "done", "next", "risks", "milestones", "cards", "budget"]
    return {"kind": kind, "title": "Website plan", "locale": "en", "sections": sections, "columns": ["due"], **more}


def words(model):
    return json.dumps(model, ensure_ascii=False)


def preview(web, drawn, **more):
    answer = caller(web.mona)("POST", f"projects/{web.project.id}/reports/preview/", options(**more))
    assert answer.status_code == 200, answer.content
    assert (answer.content, answer["Content-Type"]) == (PDF, "application/pdf")
    return drawn[-1]


@pytest.mark.feature("reports")
def test_a_plan_shows_milestones_timeline_and_phases(web, drawn):
    model = preview(web, drawn, client=str(web.client.id))
    assert model["cover"]["for"] == "Prepared for Northwind"
    assert model["cover"]["kind"] == "Project plan"
    headings = [band["heading"] for band in model["rows"] if band.get("heading")]
    assert headings == ["At a glance", "Milestones", "Timeline", "Tasks"]
    timeline = next(band["widgets"][0]["body"] for band in model["rows"] if band.get("heading") == "Timeline")
    assert [(bar["label"], bar["milestone"]) for bar in timeline["bars"]] == [
        ("Home page", False),
        ("Contact form", False),
        ("Launch", True),
    ]
    titles = [band["widgets"][0]["title"] for band in model["rows"][-2:]]
    assert titles == ["Design", "Other tasks"]
    assert "Old idea" not in words(model), "cancelled work is left out"
    assert not Report.objects.exists(), "a preview leaves nothing behind"


@pytest.mark.feature("reports")
def test_a_report_in_arabic(web, drawn):
    model = preview(web, drawn, locale="ar")
    assert (model["direction"], model["cover"]["kind"]) == ("rtl", "خطة المشروع")


@pytest.mark.feature("reports")
def test_names_and_money_are_left_out_unless_switched_on(web, drawn):
    Budget.objects.create(project=web.project, amount=1000, currency="SAR")
    Expense.objects.create(project=web.project, amount=950, currency="SAR", spent_on=TODAY)
    board = Dashboard.objects.create(name_en="Mine", owner=web.mona)
    place = {"x": 0, "y": 0, "w": 6, "h": 4}
    count = {"source": "work_items", "measures": [{"fn": "count"}], "filters": {}}
    who, how = (
        Card.objects.create(
            dashboard=board, kind="bar", title=title, layout=place, spec=count | {"group_by": {"key": key}}
        )
        for title, key in (("Who does what", "assignees__id"), ("How it stands", "priority"))
    )
    chosen = {"kind": "progress", "cards": [str(who.id), str(how.id)], "from": str(day(-30)), "to": str(TODAY)}
    model = preview(web, drawn, **chosen)
    said = words(model)
    assert "Sara" not in said and "950" not in said and "95%" not in said
    assert "This widget shows names" in said and "How it stands" in said
    assert "Budget" not in [band.get("heading") for band in model["rows"]]
    status = model["rows"][0]["widgets"][0]["body"]
    assert (status["kind"], status["label"]) == ("callout", "At risk")

    model = preview(web, drawn, **chosen, people=True, money=True)
    said = words(model)
    assert "Sara" in said and "95% spent" in said and "This widget shows names" not in said


@pytest.mark.feature("workload")
def test_time_estimates_are_left_out_unless_switched_on(web, drawn):
    card = Card.objects.create(
        dashboard=Dashboard.objects.create(name_en="Mine", owner=web.mona),
        kind="number",
        title="How long",
        layout={"x": 0, "y": 0, "w": 6, "h": 4},
        spec={"source": "work_items", "measures": [{"fn": "sum", "key": "estimated_hours"}], "filters": {}},
    )
    chosen = {"kind": "progress", "cards": [str(card.id)], "from": str(day(-30)), "to": str(TODAY)}
    assert "This widget shows names" in words(preview(web, drawn, **chosen))
    assert "This widget shows names" not in words(preview(web, drawn, **chosen, estimates=True))


@pytest.mark.feature("reports")
def test_only_whoever_may_make_reports_makes_them(web, drawn):
    address = f"projects/{web.project.id}/reports/"
    for path in (address, address + "preview/"):
        assert caller(web.sara)("POST", path, options()).status_code == 403
        assert caller(web.lina)("POST", path, options()).status_code == 404
    assert caller(web.lina)("GET", address).status_code == 404
    assert caller(web.sara)("GET", address).json() == {"results": [], "can": []}
    assert caller(web.sara)("GET", address + "widgets/").status_code == 403
    call = caller(web.mona)
    for wrong in (
        {"kind": "x"},
        {"sections": ["x"]},
        {"columns": ["note"]},
        {"from": "2027-02-01", "to": "2027-01-01"},
    ):
        assert call("POST", address, options() | wrong).status_code == 422, wrong
    other = Client.objects.create(name="Southwind")
    assert refusal(call("POST", address, options(client=str(other.id)))) == (422, "invalid")
    assert not Report.objects.exists()


def make(web, person=None, **more):
    answer = caller(person or web.mona)("POST", f"projects/{web.project.id}/reports/", options(**more))
    assert answer.status_code == 202, answer.content
    return answer.json()


def work():
    for job in Job.objects.filter(kind=reports.JOB, state="queued"):
        reports._make(job.payload)
        job.delete()


@pytest.mark.feature("reports")
def test_a_report_is_made_later_kept_and_read_by_the_project(web, drawn):
    made = make(web, client=str(web.client.id))
    assert (made["state"], made["file_url"], made["made_by"]) == ("waiting", None, "Mona")
    work()
    [row] = caller(web.sara)("GET", f"projects/{web.project.id}/reports/").json()["results"]
    assert (row["state"], row["can"], row["client"]["name"]) == ("ready", [], "Northwind")
    notice = Notification.objects.get(receiver=web.mona, data__pz__kind="project.report_ready")
    assert notice.data["pz"]["open"] == {"type": "project_report", "project": str(web.project.id), "id": made["id"]}

    for person, status in ((web.sara, 200), (web.lina, 404)):
        browser = WebClient()
        browser.force_login(person)
        answer = browser.get(row["file_url"])
        assert answer.status_code == status
    browser.force_login(web.sara)
    answer = browser.get(row["file_url"] + "?open=1")
    assert answer.content == PDF and answer["Content-Disposition"].startswith("inline")

    assert caller(web.sara)("GET", "me/").json()["reports"] == [str(web.project.id)]
    assert caller(web.lina)("GET", "me/").json()["reports"] == []
    [on_client] = caller(web.sara)("GET", f"clients/{web.client.id}/").json()["reports"]
    assert on_client["id"] == made["id"]

    again = caller(web.mona)("POST", f"reports/{made['id']}/again/")
    assert again.status_code == 202 and again.json()["id"] != made["id"]
    assert caller(web.sara)("POST", f"reports/{made['id']}/again/").status_code == 403
    assert caller(web.sara)("DELETE", f"reports/{made['id']}/").status_code == 403
    assert caller(web.mona)("DELETE", f"reports/{made['id']}/").status_code == 204
    assert not FileAsset.objects.filter(entity_type=reports.ENTITY_TYPE).exists()


@pytest.fixture
def cards(web):
    """One about work items and one about requests, on a dashboard of Mona."""
    board = Dashboard.objects.create(name_en="Mine", owner=web.mona)
    return {
        source: Card.objects.create(
            dashboard=board,
            kind="number",
            title=f"About {source}",
            layout={"x": 0, "y": 0, "w": 6, "h": 4},
            spec={"source": source, "measures": [{"fn": "count"}], "filters": {}},
        )
        for source in ("work_items", "requests")
    }


FOR_REPORTS = {"clients": "write", "work": "write", "time": "write"}


@pytest.mark.feature("reports", "security")
def test_a_token_puts_no_widget_into_a_report_that_it_could_not_read(web, drawn, cards):
    address = f"projects/{web.project.id}/reports/"
    without, some, every = (
        program(web.mona, FOR_REPORTS | more)
        for more in ({}, {"dashboards": "read"}, {"dashboards": "read", "requests": "read"})
    )
    for call, titles in ((without, []), (some, ["About work_items"]), (every, ["About work_items", "About requests"])):
        shown = call("GET", address + "widgets/")
        assert shown.status_code == 200
        assert [title for title in ("About work_items", "About requests") if title in words(shown.json())] == titles

    def chosen(*sources):
        return options("progress", cards=[str(cards[source].id) for source in sources])

    for call, body, needed in (
        (without, chosen("work_items"), {"dashboards", "work"}),
        (some, chosen("work_items", "requests"), {"dashboards", "work", "requests"}),
    ):
        for path in (address, address + "preview/"):
            answer = call("POST", path, body)
            assert refusal(answer) == (403, "area_not_given")
            assert answer.json()["details"]["areas"].keys() == needed
    assert not Report.objects.exists() and not Job.objects.filter(kind=reports.JOB).exists() and drawn == []

    # A widget that is gone, or that belongs to somebody else, is left out and needs nothing.
    cards["requests"].delete()
    kept = some("POST", address, chosen("work_items") | {"cards": [str(cards["work_items"].id), str(web.client.id)]})
    assert kept.status_code == 202, kept.content
    work()
    assert "About work_items" in words(drawn[-1])


@pytest.mark.feature("reports", "security")
def test_a_token_reads_the_file_of_a_report_with_the_areas_of_all_that_it_shows(web, drawn, cards):
    plain = make(web)["id"]
    full = make(web, kind="progress", cards=[str(card.id) for card in cards.values()])["id"]
    work()
    some = program(web.mona, FOR_REPORTS | {"dashboards": "read"})
    every = program(web.mona, FOR_REPORTS | {"dashboards": "read", "requests": "read"})
    assert [call("GET", f"reports/{plain}/file/").status_code for call in (some, every)] == [200, 200]
    assert refusal(some("GET", f"reports/{full}/file/")) == (403, "area_not_given")
    assert refusal(some("POST", f"reports/{full}/again/")) == (403, "area_not_given")
    assert every("GET", f"reports/{full}/file/").content == PDF
    # What is shown in the list, and what a new one begins with, stays as it was.
    assert "sources" not in caller(web.mona)("GET", f"projects/{web.project.id}/reports/").content.decode()

    # One from before the sources were kept could show anything.
    kept = Report.objects.get(id=full)
    kept.options.pop("sources")
    kept.save()
    assert refusal(every("GET", f"reports/{full}/file/")) == (403, "area_not_given")
    assert program(web.mona)("GET", f"reports/{full}/file/").content == PDF
    browser = WebClient()
    browser.force_login(web.mona)
    assert browser.get(f"/api/pz/reports/{full}/file/").content == PDF


@pytest.mark.feature("reports")
def test_a_report_with_money_is_only_for_those_who_may_see_it(web, drawn):
    Budget.objects.create(project=web.project, amount=1000, currency="SAR")
    made = make(web, kind="progress", money=True)
    work()
    assert caller(web.sara)("GET", f"projects/{web.project.id}/reports/").json()["results"] == []
    assert caller(web.sara)("GET", f"reports/{made['id']}/").status_code == 404
    assert caller(web.mona)("GET", f"reports/{made['id']}/").json()["state"] == "ready"


@pytest.mark.feature("reports")
def test_a_report_that_cannot_be_made_says_so(web, monkeypatch):
    def broken(model):
        raise PzError("pdf_unavailable", 502, message_key="dashboards_pdf.pdf_unavailable")

    monkeypatch.setattr(dashboard_pdf, "render", broken)
    made = make(web)
    job = SimpleNamespace(attempts=0)
    monkeypatch.setattr(jobs, "current_job", lambda: job)
    with pytest.raises(PzError):
        work()
    assert Report.objects.get().state == "waiting", "the live server may be back in a minute"
    job.attempts = 3
    work()
    assert caller(web.mona)("GET", f"reports/{made['id']}/").json()["state"] == "failed"
    assert "not made" in Notification.objects.get(receiver=web.mona).data["pz"]["text"]


@pytest.mark.feature("overview")
def test_the_overview_suggests_a_health_and_keeps_what_was_chosen(web):
    call = caller(web.mona)

    def row(person=web.mona):
        rows = caller(person)("GET", "projects/overview/").json()["results"]
        return rows[0] if rows else None

    first = row()
    assert (first["done"], first["total"], first["late"]) == (1, 4, 0)
    assert (first["starts"], first["ends"]) == (str(day(-20)), str(day(40)))
    assert (first["health"]["status"], first["health"]["reasons"]) == ("on_track", [])
    assert first["clients"] == [{"id": str(web.client.id), "name": "Northwind"}]
    assert row(web.lina) is None

    web.task("Forgotten", target_date=day(-1))
    assert row()["health"]["reasons"] == [{"code": "tasks_late", "count": 1}]
    Budget.objects.create(project=web.project, amount=1000, currency="SAR")
    Expense.objects.create(project=web.project, amount=1100, currency="SAR", spent_on=TODAY)
    assert (row()["health"]["status"], row()["money"]["share"]) == ("late", 1.1)
    theirs = row(web.sara)
    assert (theirs["health"]["status"], theirs["money"]) == ("at_risk", None), "nothing tells of money"

    address = f"projects/{web.project.id}/health/"
    assert refusal(call("PUT", address, {"status": "on_track"})) == (422, "reason_needed")
    said = call("PUT", address, {"status": "on_track", "reason": "The client moved the date."}).json()["health"]
    assert (said["status"], said["suggested"], said["chosen"]["by"]) == ("on_track", "late", "Mona")
    assert row(web.sara)["health"]["chosen"]["reason"] == "The client moved the date."
    assert caller(web.sara)("PUT", address, {"status": None}).status_code == 403
    assert caller(web.lina)("PUT", address, {"status": None}).status_code == 404
    assert call("PUT", address, {"status": None}).json()["health"]["chosen"] is None


@pytest.mark.feature("overview")
def test_views_and_export_of_the_overview(web):
    call = caller(web.sara)
    view = call("POST", "projects/overview/views/", {"name": "Late ones", "query": "health=late"})
    assert view.status_code == 201
    assert refusal(call("POST", "projects/overview/views/", {"name": "Late ones"})) == (409, "view_name_taken")
    assert caller(web.mona)("DELETE", f"projects/overview/views/{view.json()['id']}/").status_code == 404
    assert call("GET", "projects/overview/").json()["views"] == [view.json()]
    assert call("DELETE", f"projects/overview/views/{view.json()['id']}/").status_code == 204

    ids = [str(web.project.id), str(web.client.id)]
    answer = call("POST", "projects/overview/export/", {"projects": ids, "format": "csv"})
    lines = answer.content.decode("utf-8-sig").splitlines()
    assert len(lines) == 2 and lines[1].startswith("WEB,Website,On track,")
    assert "Budget" not in lines[0]


@pytest.mark.feature("budgets")
def test_managers_learn_that_a_budget_is_nearly_or_wholly_spent(web, make_user):
    budget = Budget.objects.create(project=web.project, amount=1000, currency="SAR")

    def told():
        budget_notices.tell()
        rows = Notification.objects.filter(data__pz__kind__startswith="project.budget").order_by("created_at")
        return [(row.receiver.display_name, row.data["pz"]["kind"]) for row in rows]

    def spend(amount):
        Expense.objects.create(project=web.project, amount=amount, currency="SAR", spent_on=TODAY)

    spend(790)
    assert told() == []
    spend(20)
    assert told() == [("Mona", "project.budget_near")] == told(), "once"
    spend(200)
    assert told()[1:] == [("Mona", "project.budget_spent")]
    assert told()[1:] == [("Mona", "project.budget_spent")]
    address = f"projects/{web.project.id}/budget/"
    assert caller(web.mona)("PUT", address, {"amount": "1200", "currency": "SAR"}).status_code == 200
    assert told()[2:] == [("Mona", "project.budget_near")], "another amount is another budget"
    budget.refresh_from_db()
    assert budget.told_share == 80


@pytest.mark.feature("overview")
def test_lists_are_not_in_the_overview(web):
    from projectzero.org import changes
    from projectzero.org.models import ProjectPlace

    with changes.automatic():
        ProjectPlace.objects.update_or_create(project=web.project, defaults={"kind": "list"})
    assert caller(web.mona)("GET", "projects/overview/").json()["results"] == []


def test_an_admin_without_the_project_sees_nothing_of_it(web, make_user):
    huda = make_user("huda@office.example", display_name="Huda")
    give(huda, "admin", ORG)
    assert caller(huda)("GET", "projects/overview/").json()["results"] == []
    assert caller(huda)("GET", f"projects/{web.project.id}/reports/").status_code == 404
