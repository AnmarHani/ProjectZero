# SPDX-License-Identifier: AGPL-3.0-only

import csv
import io
import uuid
from datetime import date, datetime
from types import SimpleNamespace

import pytest
from django.test import Client
from openpyxl import load_workbook

from projectzero.core import i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.items import exports
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.items.second_name_models import SecondName
from projectzero.org import changes, roles
from projectzero.org.models import Department
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give
from plane.celery import app
from plane.db.models import (
    Cycle,
    CycleIssue,
    ExporterHistory,
    Issue,
    IssueAssignee,
    IssueLabel,
    IssueView,
    Label,
    Module,
    ModuleIssue,
    Project,
    State,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("import_export")]

EXPORT = "exports/work-items/"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def web(workspace, make_user):
    """The project Website, where Huda manages, Sara works and Vera reads, with three work items that Huda wrote and
    one that Vera wrote. App is a project in which only Huda works."""
    website, app = (
        Project.objects.create(name=name, identifier=code, workspace=workspace, network=0)
        for name, code in (("Website", "WEB"), ("App", "APP"))
    )
    people = {
        name: make_user(f"{name}@web.example.com", display_name=name.title(), language=language)
        for name, language in (("huda", "en"), ("sara", "en"), ("vera", "en"), ("amal", "ar"))
    }
    for name, role in (("huda", "manager"), ("sara", "editor"), ("vera", "reader"), ("amal", "editor")):
        give(people[name], role, {"project": website.id})
    give(people["huda"], "editor", {"project": app.id})
    items = [
        Issue.objects.create(name=name, project=website, priority=priority)
        for name, priority in (("Laptop", "high"), ("Desk", "low"), ("=HYPERLINK(1)", "none"))
    ]
    by_vera = Issue.objects.create(name="Chair", project=website)
    closed = Issue.objects.create(name="SECRET plan", project=app)
    # Plane writes who is signed in, and nobody is here.
    Issue.objects.exclude(id=by_vera.id).update(created_by=people["huda"])
    Issue.objects.filter(id=by_vera.id).update(created_by=people["vera"])
    return SimpleNamespace(
        project=website,
        app=app,
        items=items,
        by_vera=by_vera,
        closed=closed,
        **people,
    )


def export(user, status=200, **body):
    response = caller(user)("POST", EXPORT, {"format": "csv", **body})
    assert response.status_code == status, response.content
    return response


def table(response):
    """The rows of a CSV answer, header first."""
    text = response.content.decode("utf-8")
    assert text.startswith("\ufeff")
    return list(csv.reader(io.StringIO(text[1:])))


def sheet(response):
    assert response["Content-Type"] == XLSX
    return load_workbook(io.BytesIO(response.content)).active


def ids(rows):
    return [row[0] for row in rows[1:]]


def ref(item):
    item.refresh_from_db()
    return f"{item.project.identifier}-{item.sequence_id}"


class TestRows:
    def test_the_rows_of_the_list_in_its_order(self, web):
        laptop, desk, formula = web.items
        rows = table(export(web.sara, project=str(web.project.id)))
        assert rows[0] == ["ID", "Title"]
        assert ids(rows) == [ref(item) for item in (web.by_vera, formula, desk, laptop)]
        assert rows[2][1] == "'=HYPERLINK(1)"
        rows = table(export(web.sara, project=str(web.project.id), params={"order_by": "sequence_id"}))
        assert ids(rows) == [ref(item) for item in (laptop, desk, formula, web.by_vera)]

    def test_the_filters_of_the_list(self, web):
        laptop, desk, _ = web.items
        given = {"priority": "high,low", "order_by": "sequence_id"}
        assert ids(table(export(web.sara, project=str(web.project.id), params=given))) == [ref(laptop), ref(desk)]
        rich = {"filters": {"and": [{"created_by_id": str(web.vera.id)}]}}
        assert ids(table(export(web.sara, project=str(web.project.id), params=rich))) == [ref(web.by_vera)]

    def test_the_same_as_plane_lists(self, web, monkeypatch):
        monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
        Issue.objects.create(name="Archived", project=web.project, archived_at=date.today())
        query = {"order_by": "-priority", "priority": "high,low,none", "sub_issue": "false"}
        for person in (web.sara, web.vera):
            listed = Client()
            listed.force_login(person)
            plane = listed.get(f"/api/workspaces/northwind/projects/{web.project.id}/issues/", query)
            assert plane.status_code == 200, plane.content
            shown = [f"WEB-{item['sequence_id']}" for item in plane.json()["results"]]
            assert ids(table(export(person, project=str(web.project.id), params=query))) == shown

    def test_a_cycle_and_a_module(self, web):
        laptop, desk, _ = web.items
        sprint = Cycle.objects.create(name="Sprint 1", project=web.project, owned_by=web.huda)
        CycleIssue.objects.create(cycle=sprint, issue=laptop, project=web.project)
        design = Module.objects.create(name="Design", project=web.project)
        ModuleIssue.objects.create(module=design, issue=desk, project=web.project)
        got = export(web.sara, project=str(web.project.id), cycle=str(sprint.id))
        assert ids(table(got)) == [ref(laptop)]
        assert 'filename="Sprint 1 ' in got["Content-Disposition"]
        assert ids(table(export(web.sara, project=str(web.project.id), module=str(design.id)))) == [ref(desk)]
        other = Cycle.objects.create(name="Elsewhere", project=web.app, owned_by=web.huda)
        assert refusal(export(web.huda, 404, project=str(web.project.id), cycle=str(other.id))) == (404, "not_found")
        assert export(web.sara, 422, cycle=str(sprint.id)).json()["code"] == "invalid"

    def test_a_guest_gets_what_they_wrote(self, web):
        assert ids(table(export(web.vera, project=str(web.project.id)))) == [ref(web.by_vera)]
        Project.objects.filter(id=web.project.id).update(guest_view_all_features=True)
        assert len(ids(table(export(web.vera, project=str(web.project.id))))) == 4

    def test_a_project_they_cannot_open_is_like_none(self, web, make_user):
        answers = {
            (response.status_code, response.content)
            for person in (web.sara, make_user("x@example.com"))
            for project in (web.app.id, uuid.uuid4())
            for response in [export(person, 404, project=str(project))]
        }
        assert len(answers) == 1

    def test_a_queue_is_like_none(self, web):
        with changes.automatic():
            Department.objects.create(code="IT", name_en="IT", queue_project=web.project)
        assert refusal(export(web.sara, 404, project=str(web.project.id))) == (404, "not_found")
        assert ids(table(export(web.huda))) == [ref(web.closed)]

    def test_every_project_of_theirs(self, web):
        assert sorted(ids(table(export(web.huda)))) == sorted(
            ref(item) for item in [*web.items, web.by_vera, web.closed]
        )
        assert web.closed.name not in export(web.sara).content.decode()
        assert ids(table(export(web.vera))) == [ref(web.by_vera)]

    def test_too_many_rows(self, web, monkeypatch):
        monkeypatch.setattr(exports, "MOST_ROWS", 3)
        refused = export(web.sara, 422, project=str(web.project.id))
        assert refusal(refused) == (422, "too_many_rows")
        assert refused.json()["message"] == i18n.t("exports.too_many_rows", "en", count=4, limit=3)
        assert ids(table(export(web.sara, project=str(web.project.id), params={"priority": "high"}))) == [
            ref(web.items[0])
        ]


class TestColumns:
    def test_plane_columns(self, web):
        laptop, desk, _ = web.items
        started = State.objects.create(name="In Progress", group="started", project=web.project, color="#000")
        SecondName.objects.create(kind="state", thing_id=started.id, name_ar="قيد التنفيذ")
        Issue.objects.filter(id=laptop.id).update(state=started)
        bug = Label.objects.create(name="Bug", project=web.project)
        SecondName.objects.create(kind="label", thing_id=bug.id, name_ar="خلل")
        IssueLabel.objects.create(issue=laptop, label=bug, project=web.project)
        IssueAssignee.objects.create(issue=laptop, assignee=web.sara, project=web.project)
        child = Issue.objects.create(name="Charger", project=web.project, parent=laptop, created_by=web.huda)
        secret_child = Issue.objects.create(name="Key", project=web.project, parent=web.closed, created_by=web.huda)
        Issue.objects.filter(id=secret_child.id).update(parent=web.closed)
        columns = ["state", "priority", "assignee", "labels", "sub_issue_count", "not_a_column"]
        given = {"order_by": "sequence_id", "sub_issue": "true"}
        rows = table(export(web.sara, project=str(web.project.id), columns=columns, params=given))
        assert rows[0] == ["ID", "Title", "Parent", "Status", "Priority", "Assignees", "Labels", "Sub-work items"]
        assert rows[1] == [ref(laptop), "Laptop", "", "In Progress", "High", "Sara", "Bug", "1"]
        assert rows[2][4] == "Low"
        by_ref = {row[0]: row for row in rows}
        assert by_ref[ref(child)][2] == ref(laptop)
        assert by_ref[ref(secret_child)][2] == ""
        assert (
            "APP" not in export(web.sara, project=str(web.project.id), columns=columns, params=given).content.decode()
        )

        rows = list(sheet(export(web.amal, project=str(web.project.id), columns=columns, format="xlsx")).values)
        assert rows[0][:4] == ("المعرّف", "العنوان", "الحالة", "الأولوية")
        laptop_row = next(row for row in rows if row[0] == ref(laptop))
        assert laptop_row[2:6] == ("قيد التنفيذ", "عالية", "Sara", "خلل")

    def test_custom_fields(self, web):
        laptop, desk, _ = web.items
        price = Field.objects.create(
            type="money",
            name_en="Price",
            name_ar="السعر",
            scope_type="project",
            project=web.project,
            config={"currency": "KWD"},
        )
        due = Field.objects.create(type="date", name_en="Due", scope_type="project", project=web.project)
        done = Field.objects.create(type="progress", name_en="Done", scope_type="project", project=web.project)
        size = Field.objects.create(type="dropdown", name_en="Size", scope_type="project", project=web.project)
        large = FieldOption.objects.create(field=size, name_en="Large", name_ar="كبير")
        cost = Field.objects.create(type="number", name_en="Cost", scope_type="project", project=web.project)
        FieldRole.objects.create(field=cost, role=roles.builtin("manager"), can_view=True)
        given = {str(price.id): "10.5", str(due.id): "2026-03-01", str(done.id): 40, str(size.id): str(large.id)}
        saved = caller(web.huda)("PUT", f"items/{laptop.id}/values/", {**given, str(cost.id): "7"})
        assert saved.status_code == 200, saved.content
        columns = [f"{exports.FIELD_PREFIX}{field.id}" for field in (price, due, done, size, cost)]
        given = {"order_by": "sequence_id"}

        rows = table(export(web.sara, project=str(web.project.id), columns=columns, params=given))
        assert rows[0] == ["ID", "Title", "Price (KWD)", "Due", "Done", "Size"]
        assert rows[1][2:] == ["10.5", "2026-03-01", "40%", "Large"]
        assert rows[2][2:] == ["", "", "", ""]
        assert table(export(web.huda, project=str(web.project.id), columns=columns, params=given))[1][-1] == "7"

        book = sheet(export(web.sara, project=str(web.project.id), columns=columns, params=given, format="xlsx"))
        price_cell, due_cell, done_cell = book["C2"], book["D2"], book["E2"]
        assert price_cell.value == 10.5
        assert due_cell.value == datetime(2026, 3, 1) and due_cell.number_format == "yyyy-mm-dd"
        assert done_cell.value == 0.4 and done_cell.number_format == "0%"
        arabic = sheet(export(web.amal, project=str(web.project.id), columns=columns, params=given, format="xlsx"))
        assert arabic.sheet_view.rightToLeft is True
        assert (arabic["C1"].value, arabic["F2"].value) == ("السعر (KWD)", "كبير")


class TestFile:
    def test_an_excel_file(self, web):
        got = export(web.sara, project=str(web.project.id), columns=["created_on"], format="xlsx")
        assert got["Cache-Control"] == "no-store"
        assert got["Content-Disposition"] == f'attachment; filename="Website {date.today().isoformat()}.xlsx"'
        book = sheet(got)
        assert book.freeze_panes == "A2"
        assert book.auto_filter.ref == "A1:C5"
        assert book.sheet_view.rightToLeft in (None, False)
        assert book["A1"].font.bold
        assert isinstance(book["C2"].value, datetime)
        assert book["B3"].value == "'=HYPERLINK(1)"

    def test_the_name_of_a_view(self, web):
        public = IssueView.objects.create(name="Open laptops", project=web.project, owned_by=web.huda, access=1)
        private = IssueView.objects.create(name="SECRET view", project=web.project, owned_by=web.huda, access=0)
        named = export(web.sara, project=str(web.project.id), view=str(public.id))["Content-Disposition"]
        assert "Open laptops" in named
        hidden = export(web.sara, project=str(web.project.id), view=str(private.id))["Content-Disposition"]
        assert "SECRET" not in hidden and "Website" in hidden
        assert (
            "SECRET view" in export(web.huda, project=str(web.project.id), view=str(private.id))["Content-Disposition"]
        )

    @pytest.mark.feature("import_export")
    def test_recorded(self, web):
        export(web.sara, project=str(web.project.id), format="xlsx")
        export(web.huda)
        first, second = AuditEntry.objects.filter(action="export.requested").order_by("at")
        assert (first.actor_id, first.project_id) == (web.sara.id, web.project.id)
        assert first.after == {"format": "xlsx", "projects": [str(web.project.id)], "rows": 4}
        assert (second.project_id, second.after["rows"], second.after["projects"]) == (None, 5, [])

    def test_wrong_bodies(self, web):
        for body in ({"format": "pdf"}, {"format": "csv", "columns": "state"}, {"format": "csv", "project": "x"}):
            assert caller(web.sara)("POST", EXPORT, body).status_code in (400, 422)


def test_the_export_of_a_list_is_in_the_history_of_whoever_made_it(web, client):
    export(web.sara, project=str(web.project.id))
    export(web.huda, format="xlsx")
    [mine] = ExporterHistory.objects.filter(initiated_by=web.sara)
    assert (mine.project, mine.provider, mine.status, mine.url) == ([web.project.id], "csv", "completed", None)

    client.force_login(web.sara)
    listed = client.get("/api/workspaces/northwind/export-issues/?per_page=10&cursor=10:0:0").json()["results"]
    assert [(row["name"], row["project"]) for row in listed] == [("list", [str(web.project.id)])]


def test_a_refused_export_leaves_no_history(web):
    export(web.sara, 404, project=str(web.app.id))
    assert not ExporterHistory.objects.exists()
