# SPDX-License-Identifier: AGPL-3.0-only

"""Work items from a CSV or Excel file, from the file to the undo."""

import csv
import io
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone
from openpyxl import Workbook

from projectzero.auto import events
from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.items import status_sets, values
from projectzero.items.field_models import Field, FieldOption, Value
from projectzero.items.import_models import TaskImport, TaskImportRow
from projectzero.items.imports import cells, work
from projectzero.items.second_name_models import SecondName
from projectzero.org import changes
from projectzero.tests.desk import both, caller, refusal
from projectzero.tests.give import ORG, give
from plane.db.models import (
    Cycle,
    CycleIssue,
    Estimate,
    EstimatePoint,
    FileAsset,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueComment,
    IssueLabel,
    Label,
    Module,
    ModuleIssue,
    Notification,
    Project,
    State,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("import_export")]


@pytest.fixture
def web(workspace, make_user):
    """The project Website, which Mona manages, where Sara and Omar work and Vera reads. Nour knows another project."""
    give(workspace.owner, "admin", ORG)
    project, other = (
        Project.objects.create(name=name, identifier=code, workspace=workspace, network=0, module_view=True)
        for name, code in (("Website", "WEB"), ("Elsewhere", "ELSE"))
    )
    status_sets.initialize(workspace.owner, project, None)
    people = {name: make_user(f"{name}@example.com", display_name=name.title()) for name in ("mona", "sara", "omar")}
    people |= {name: make_user(f"{name}@example.com", display_name=name.title()) for name in ("vera", "nour")}
    for name, role in (("mona", "manager"), ("sara", "editor"), ("omar", "editor"), ("vera", "reader")):
        give(people[name], role, {"project": project.id})
    give(people["nour"], "manager", {"project": other.id})
    return SimpleNamespace(project=project, other=other, path=f"projects/{project.id}/imports/", **people)


def text(*rows, separator=","):
    out = io.StringIO()
    csv.writer(out, delimiter=separator).writerows(rows)
    return out.getvalue().encode()


def upload(web, user, content, name="tasks.csv", status=201):
    client = Client()
    client.force_login(user)
    response = client.post(f"/api/pz/{web.path}", {"file": SimpleUploadedFile(name, content)})
    assert response.status_code == status, response.content
    return response.json()


def options(found, **given):
    """What the window sends: the columns as they are matched, and what the person changed."""
    columns = {str(column["index"]): column["field"] for column in found["columns"] if column["field"]}
    return {"columns": columns} | {key: found["sheet"][key] for key in ("sheet", "encoding", "separator")} | given


def review(web, user, found, status=200, **given):
    response = caller(user)("POST", f"{web.path}{found['id']}/review/", options(found, **given))
    assert response.status_code == status, response.content
    return response.json()


def start(web, user, found, status=200, **given):
    response = caller(user)("POST", f"{web.path}{found['id']}/start/", options(found, **given))
    assert response.status_code == status, response.content
    return response.json()


def bring(web, user, *rows, **given):
    """From the rows to the finished import."""
    found = upload(web, user, text(*rows))
    start(web, user, found, **given)
    jobs.run_due()
    return state(web, user, found["id"])


def state(web, user, id):
    return caller(user)("GET", f"{web.path}{id}/").json()


def undo(web, user, id):
    response = caller(user)("POST", f"{web.path}{id}/undo/")
    assert response.status_code == 200, response.content
    jobs.run_due()
    return state(web, user, id)


def fields(found):
    return [column["field"] for column in found["columns"]]


def codes(found):
    return [(problem["row"], problem["column"], problem["message"]) for problem in found["problems"]]


def items(web):
    return {item.name: item for item in Issue.issue_objects.filter(project=web.project)}


class TestColumns:
    def test_names_in_both_languages_and_from_other_programs(self, web):
        found = upload(web, web.sara, text(["Task name", "الحالة", "Assigned to", "Deadline", "Tags", "Colour"], ["A"]))
        assert fields(found) == ["title", "state", "assignee", "due_date", "labels", None]
        found = upload(web, web.sara, text(["المهمة", "Status", "الأولوية", "تاريخ البدء", "الوصف"], ["أ"]))
        assert fields(found) == ["title", "state", "priority", "start_date", "description"]

    @pytest.mark.parametrize(
        "names, cells, expected",
        [
            (["Who"], ["somebody"], ["assignee"]),
            (["Colleague"], ["omar@example.com", "", "Sara <sara@example.com>, omar@example.com"], ["assignee"]),
            # The first that no name has claimed, and never who made the work item.
            (["Created by", "A", "B"], ["omar@example.com"], [None, "assignee", None]),
            (["أنشأه"], ["omar@example.com"], [None]),
            (["A", "Owner"], ["omar@example.com"], [None, "assignee"]),
            # Nearly all of the filled cells.
            (["A"], ["omar@example.com"] * 4 + ["nobody@example.com"], ["assignee"]),
            (["A"], ["omar@example.com"] * 3 + ["nobody@example.com"], [None]),
            (["A"], ["Omar"], [None]),
            (["A"], [""], [None]),
        ],
    )
    def test_addresses_of_members_are_the_assignees(self, web, names, cells, expected):
        rows = [[f"Task {number}", *[cell] * len(names)] for number, cell in enumerate(cells)]
        assert fields(upload(web, web.sara, text(["Title", *names], *rows))) == ["title", *expected]

    def test_fields_of_the_project(self, web):
        Field.objects.create(
            scope_type="project", project=web.project, type="money", name_en="Budget", config={"currency": "SAR"}
        )
        Field.objects.create(
            scope_type="project", project=web.project, type="date", name_en="Kick-off", name_ar="الانطلاق"
        )
        Field.objects.create(scope_type="project", project=web.project, type="formula", name_en="Total")
        found = upload(web, web.sara, text(["Title", "Budget (SAR)", "الانطلاق", "Total"], ["A"]))
        assert [field and field.split("_")[0] for field in fields(found)] == [
            "title",
            "customproperty",
            "customproperty",
            None,
        ]
        assert "Total" not in [field["label"] for field in found["fields"]]

    def test_a_field_takes_one_column_and_the_title_is_needed(self, web):
        found = upload(web, web.sara, text(["Name", "Title"], ["A", "B"]))
        assert fields(found) == ["title", None]
        again = caller(web.sara)("POST", f"{web.path}{found['id']}/review/", {"columns": {"0": "title", "1": "title"}})
        assert again.status_code == 422
        assert not review(web, web.sara, found, columns={"0": "description"})["has_title"]
        refused = start(web, web.sara, found, status=422, columns={"0": "description"})
        assert refused["code"] == "no_title_column"

    def test_the_encoding_and_the_sheet_can_be_corrected(self, web):
        found = upload(web, web.sara, "Title\nÄrger\n".encode("cp1252"))
        assert found["preview"]["rows"][0]["cells"] == ["Ärger"]
        arabic = review(web, web.sara, found, encoding="windows-1256", columns=None)
        assert arabic["sheet"]["encoding"] == "windows-1256"
        assert arabic["preview"]["rows"][0]["cells"] != ["Ärger"]
        book = Workbook()
        book.active.append(["Title"])
        book.create_sheet("More").append(["Task", "Due"])
        out = io.BytesIO()
        book.save(out)
        found = upload(web, web.sara, out.getvalue(), "tasks.xlsx")
        assert found["sheet"]["sheets"] == ["Sheet", "More"]
        assert fields(review(web, web.sara, found, sheet="More", columns=None)) == ["title", "due_date"]


class TestValues:
    def test_every_field(self, web):
        design = Module.objects.create(name="Design", project=web.project)
        Project.objects.filter(id=web.project.id).update(cycle_view=True)
        sprint = Cycle.objects.create(name="Sprint 1", project=web.project, owned_by=web.mona)
        urgent = Label.objects.create(name="Later, maybe", project=web.project)
        points = Estimate.objects.create(name="Points", project=web.project, type="points")
        three = EstimatePoint.objects.create(estimate=points, project=web.project, key=3, value="3")
        Project.objects.filter(id=web.project.id).update(estimate=points)
        head = ["Title", "Description", "Status", "Priority", "Assignees", "Start date", "Due date", "Labels"]
        head += ["Estimate", "Modules", "Cycle"]
        row = ["  Home   page ", "First\n\n<b>Second</b>", "in progress", "HIGH", "sara@example.com; OMAR@example.com"]
        row += ["2026-03-01", "15 March 2026", "later, maybe", "3", "design", "sprint 1"]
        done = bring(web, web.mona, head, row)
        assert done["state"] == "done" and done["counts"]["done"] == 1, done
        item = items(web)["Home page"]
        assert item.description_html == "<p>First</p><p>&lt;b&gt;Second&lt;/b&gt;</p>"
        assert (item.state.name, item.priority, item.estimate_point_id) == ("In Progress", "high", three.id)
        assert (item.start_date, item.target_date) == (date(2026, 3, 1), date(2026, 3, 15))
        assert set(IssueAssignee.objects.filter(issue=item).values_list("assignee", flat=True)) == {
            web.sara.id,
            web.omar.id,
        }
        assert IssueLabel.objects.get(issue=item).label_id == urgent.id
        assert ModuleIssue.objects.get(issue=item).module_id == design.id
        assert CycleIssue.objects.get(issue=item).cycle_id == sprint.id
        assert item.created_by_id == web.mona.id

    def test_custom_fields(self, web):
        def field(type, name, **more):
            return Field.objects.create(scope_type="project", project=web.project, type=type, name_en=name, **more)

        related = Issue.objects.create(name="Related", project=web.project)
        hidden = Issue.objects.create(name="Hidden", project=web.other)
        cost, share, ready = field("money", "Cost"), field("progress", "Share"), field("checkbox", "Ready")
        size, link, near = field("dropdown", "Size"), field("link", "Page"), field("relation", "Near")
        large = FieldOption.objects.create(field=size, name_en="Large", name_ar="كبير")
        head = ["Title", "Cost", "Share", "Ready", "Size", "Page", "Near"]
        found = upload(
            web,
            web.sara,
            text(
                head,
                ["A", "1,250.50", "50%", "نعم", "كبير", "https://example.com", f"WEB-{related.sequence_id}"],
                ["B", "much", "150", "perhaps", "Large", "no link", f"ELSE-{hidden.sequence_id}"],
            ),
        )
        assert {row for row, _, _ in codes(found)} == {3}
        assert len(found["problems"]) == 5
        start(web, web.sara, found, leave_out=True)
        jobs.run_due()
        given = values.read([items(web)["A"].id])[items(web)["A"].id]
        assert given[str(cost.id)] in ("1250.50", "1250.5", 1250.5)
        assert (given[str(share.id)], given[str(ready.id)], given[str(size.id)]) == (50, True, str(large.id))
        assert given[str(link.id)] == "https://example.com"
        assert given[str(near.id)] == str(related.id)
        assert "B" not in items(web)

    def test_text_that_looks_like_a_formula_stays_as_it_is(self, web):
        bring(web, web.sara, ["Title", "Description"], ["=1+1", "@SUM(A1)"], ["'-5", "+1"])
        assert set(items(web)) == {"=1+1", "'-5"}
        assert items(web)["=1+1"].description_html == "<p>@SUM(A1)</p>"

    def test_an_unclear_order_of_dates_is_asked(self, web):
        rows = [["Title", "Due", "Start"], ["A", "03/04/2026", "20/01/2026"], ["B", "05/06/2026", "01/02/2026"]]
        found = upload(web, web.sara, text(*rows))
        assert [(column["date_order"], column["asks_order"]) for column in found["columns"]] == [
            (None, False),
            ("ask", True),
            ("dmy", False),
        ]
        assert start(web, web.sara, found, status=422)["code"] == "dates_undecided"
        start(web, web.sara, found, dates={"1": "mdy"}, leave_out=True)
        jobs.run_due()
        assert items(web)["A"].target_date == date(2026, 3, 4)
        assert items(web)["B"].start_date == date(2026, 2, 1)

    def test_a_moment_with_a_time_zone_is_the_day_that_the_organization_has(self, web):
        OrgSettings.get()
        OrgSettings.objects.update(timezone="Asia/Riyadh")
        assert cells.day("2026-03-09T21:00:00Z", None) == date(2026, 3, 10)
        rows = [["Title", "Due"], ["Next day", "2026-03-09T21:00:00Z"], ["Same day", "2026-03-09T20:59:00Z"]]
        never = "9999-12-31T23:00:00Z"
        found = upload(web, web.sara, text(*rows, ["Never", never]))
        assert [row["cells"][1] for row in found["preview"]["rows"]] == ["2026-03-10", "2026-03-09", never]
        assert [problem["row"] for problem in found["problems"]] == [4]

    def test_an_exported_file_comes_back(self, web):
        parent = Issue.objects.create(name="Parent", project=web.project, priority="high", target_date=date(2026, 5, 6))
        Issue.objects.create(name="Child", project=web.project, parent=parent)
        for language, file_format in (("en", "csv"), ("ar", "xlsx")):
            web.sara.profile.language = language
            web.sara.profile.save()
            body = {"format": file_format, "project": str(web.project.id), "columns": ["state", "priority", "due_date"]}
            file = caller(web.sara)("POST", "exports/work-items/", body | {"params": {"sub_issue": "true"}})
            found = upload(web, web.sara, file.content, f"tasks.{file_format}")
            assert fields(found) == ["id", "title", "parent", "state", "priority", "due_date"], language
            assert all(problem["is_warning"] for problem in found["problems"]), found["problems"]
            start(web, web.sara, found, status=200)
            jobs.run_due()
            made = Issue.objects.filter(project=web.project, name="Child").order_by("-sequence_id").first()
            assert made.parent.name == "Parent" and made.parent_id != parent.id
            assert (made.parent.priority, made.parent.target_date) == ("high", date(2026, 5, 6))


class TestNamesThatAreNew:
    def test_only_who_may_make_a_label_is_offered_one(self, web):
        rows = [["Title", "Labels", "Status"], ["A", "Garden, Roof", "Waiting"], ["B", "Roof", ""]]
        by_sara = upload(web, web.sara, text(*rows))
        assert {(one["value"], one["rows"], one["can_make"]) for one in by_sara["unknown"]} == {
            ("Roof", 2, False),
            ("Garden", 1, False),
            ("Waiting", 1, False),
        }
        answers = {"1": {"Roof": "new", "Garden": ""}, "2": {"Waiting": "new"}}
        assert start(web, web.sara, by_sara, status=422, values=answers)["code"] == "nothing_to_import"
        by_mona = upload(web, web.mona, text(*rows))
        assert all(one["can_make"] for one in by_mona["unknown"] if one["field"] == "labels")

    def test_labels_statuses_and_options_are_made(self, web, workspace):
        size = Field.objects.create(scope_type="project", project=web.project, type="dropdown", name_en="Size")
        small = FieldOption.objects.create(field=size, name_en="Small", position=1)
        give(workspace.owner, "manager", {"project": web.project.id})
        rows = [["Title", "Labels", "Status", "Size"], ["A", "Roof", "تم التحقق", "Huge"], ["B", "roof", "", "Small"]]
        found = upload(web, workspace.owner, text(*rows))
        answers = {"1": {"Roof": "new", "roof": "new"}, "2": {"تم التحقق": "new"}, "3": {"Huge": "new"}}
        start(web, workspace.owner, found, values=answers)
        jobs.run_due()
        [label] = Label.objects.filter(project=web.project, name__iexact="roof")
        assert IssueLabel.objects.filter(label=label).count() == 2
        state = items(web)["A"].state
        assert "تم التحقق" in {
            state.name,
            *SecondName.objects.filter(thing_id=state.id).values_list("name_ar", flat=True),
        }
        assert [option.name_en for option in size.options.order_by("position")] == ["Small", "Huge"]
        assert not size.options.get(id=small.id).archived

    def test_what_only_left_out_rows_name_is_not_made(self, web):
        found = upload(web, web.mona, text(["Title", "Labels"], ["", "Roof"], ["B", ""]))
        start(web, web.mona, found, values={"1": {"Roof": "new"}}, leave_out=True)
        jobs.run_due()
        assert not Label.objects.filter(name="Roof").exists()
        assert set(items(web)) == {"B"}

    def test_a_person_is_known_by_email_address_only(self, web):
        rows = [["Title", "Assignee"], ["A", "Omar"], ["B", "nour@example.com"], ["C", "nobody@example.com"]]
        found = upload(web, web.sara, text(*rows))
        # Somebody who is not in the project and somebody who does not exist look the same.
        assert len({(message, one["can_make"]) for (_, _, message), one in zip(codes(found), found["unknown"])}) == 1
        assert {choice["label"] for choice in found["choices"]["assignee"]} == {"Mona", "Sara", "Omar"}
        answers = {"1": {"Omar": str(web.omar.id), "nour@example.com": str(web.nour.id), "nobody@example.com": ""}}
        again = review(web, web.sara, found, values=answers)
        assert [row for row, _, _ in codes(again)] == [3]
        start(web, web.sara, found, values=answers, leave_out=True)
        jobs.run_due()
        assert IssueAssignee.objects.get(issue=items(web)["A"]).assignee_id == web.omar.id
        assert not IssueAssignee.objects.filter(issue=items(web)["C"]).exists()


class TestRowsTogether:
    def test_parents_by_number_and_by_title(self, web):
        there = Issue.objects.create(name="In the project", project=web.project)
        done = bring(
            web,
            web.sara,
            ["No", "Title", "Parent"],
            ["1.1", "Child", "1"],
            ["1", "Top", ""],
            ["", "Grandchild", "child"],
            ["", "By number", f"web-{there.sequence_id}"],
            ["", "By title", "In the project"],
        )
        assert done["counts"]["done"] == 5
        made = items(web)
        assert made["Child"].parent.name == "Top"
        assert made["Grandchild"].parent.name == "Child"
        assert made["By number"].parent_id == made["By title"].parent_id == there.id

    def test_what_cannot_hang_anywhere(self, web):
        rows = [["Title", "Parent"], ["A", "B"], ["B", "A"], ["C", "Nothing"], ["D", "C"], ["Twin", ""], ["Twin", ""]]
        found = upload(web, web.sara, text(*rows, ["E", "Twin"], ["", ""], ["F", ""]))
        messages = dict((row, message) for row, _, message in codes(found) if row not in (6, 7))
        assert messages[2] == messages[3] == "The parents lead back to this row."
        assert messages[4] == "The parent is neither in the file nor in the project."
        assert messages[5] == "The parent of this row is not imported."
        assert messages[8].startswith("More than one work item")
        start(web, web.sara, found, leave_out=True)
        jobs.run_due()
        assert set(items(web)) == {"Twin", "F"}

    def test_the_same_title_is_only_a_warning(self, web):
        Issue.objects.create(name="Old", project=web.project)
        found = upload(web, web.sara, text(["Title"], ["Old"], ["Two"], ["Two"]))
        assert [problem["is_warning"] for problem in found["problems"]] == [True] * 3
        start(web, web.sara, found)

    def test_problems_as_a_file(self, web):
        found = upload(web, web.sara, text(["Title", "Due"], ["A", "=SUM(1)"], ["", "2026-01-01"], ["B", ""]))
        assert start(web, web.sara, found, status=422)["code"] == "rows_have_problems"
        response = caller(web.sara)("GET", f"{web.path}{found['id']}/problems/")
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert rows == [
            ["Row", "Column", "In the file", "Problem"],
            ["2", "Due", "'=SUM(1)", "This is not a date that can be read."],
            ["3", "Title", "", "The row has no title."],
        ]


class TestRun:
    def test_notices_and_audit(self, web):
        rows = [["Title", "Assignee"], ["A", "omar@example.com"], ["B", "omar@example.com"], ["C", "mona@example.com"]]
        done = bring(web, web.mona, *rows)
        assert done["counts"] == {"total": 3, "done": 3, "failed": 0, "left_out": 0}
        [told] = Notification.objects.filter(receiver=web.omar)
        assert told.data["pz"]["kind"] == "import.assigned" and "2" in told.data["pz"]["text"]
        [ended] = Notification.objects.filter(receiver=web.mona)
        assert ended.data["pz"]["kind"] == "import.finished"
        assert not Notification.objects.filter(receiver=web.sara).exists()
        [entry] = AuditEntry.objects.filter(action="items.imported")
        assert entry.after == {"format": "csv", "rows": 3}
        assert caller(web.mona)("GET", web.path).json()["results"][0]["id"] == done["id"]

    def test_a_batch_that_fails_is_reported_and_the_others_stay(self, web, monkeypatch):
        monkeypatch.setattr(work, "BATCH", 2)
        make = work.plane_create.create_item

        def broken(project, data):
            if data["name"] == "C":
                raise RuntimeError("the disk is full")
            return make(project, data)

        monkeypatch.setattr(work.plane_create, "create_item", broken)
        done = bring(web, web.sara, ["Title"], ["A"], ["B"], ["C"], ["D"], ["E"])
        assert set(items(web)) == {"A", "B", "E"}
        assert (done["counts"]["done"], done["counts"]["failed"]) == (3, 2)
        assert [problem["row"] for problem in done["problems"]] == [4, 5]
        assert "disk" not in str(done)

    def test_a_batch_that_fails_at_its_end_is_not_counted_as_made(self, web, monkeypatch):
        write = work._write

        def broken(*args):
            write(*args)
            raise RuntimeError("the disk is full")

        monkeypatch.setattr(work, "_write", broken)
        done = bring(web, web.sara, ["Title"], ["A"], ["B"])
        assert done["counts"] == {"total": 2, "done": 0, "failed": 2, "left_out": 0}
        assert not items(web)

    def test_a_slow_review_does_not_reach_an_import_that_has_started(self, web, monkeypatch):
        found, read = upload(web, web.sara, text(["Title"], ["A"])), work.plan_of

        def slow(one, options):
            plan = read(one, options)
            # Meanwhile, in the other window.
            monkeypatch.setattr(work, "plan_of", read)
            start(web, web.sara, found)
            return plan

        monkeypatch.setattr(work, "plan_of", slow)
        assert review(web, web.sara, found, status=409, columns={"0": "description"})["code"] == "import_started"
        jobs.run_due()
        assert set(items(web)) == {"A"}

    def test_a_refused_row_does_not_take_its_batch_along(self, web, monkeypatch):
        make = work.plane_create.create_item

        def refusing(project, data):
            if data["name"] == "B":
                raise work.plane_create.NotMade({"name": ["no"]})
            return make(project, data)

        monkeypatch.setattr(work.plane_create, "create_item", refusing)
        done = bring(web, web.sara, ["Title", "Parent"], ["A", ""], ["B", ""], ["C", "B"])
        assert set(items(web)) == {"A"}
        assert (done["counts"]["done"], done["counts"]["failed"]) == (1, 2)

    def test_it_goes_on_where_it_stopped(self, web, monkeypatch):
        monkeypatch.setattr(work, "BATCH", 1)
        found = upload(web, web.sara, text(["Title", "Parent"], ["A", ""], ["B", "A"], ["C", "B"]))
        start(web, web.sara, found)
        assert work.execute(found["id"], seconds=-1) is False
        assert state(web, web.sara, found["id"])["state"] == "running"
        assert len(items(web)) == 1
        assert work.execute(found["id"]) is True
        made = items(web)
        assert len(made) == 3 and made["C"].parent.name == "B"
        assert Issue.objects.filter(project=web.project).count() == 3

    def test_only_one_at_a_time_and_each_file_once(self, web):
        first, second = (upload(web, web.sara, text(["Title"], [name])) for name in "AB")
        start(web, web.sara, first)
        assert start(web, web.sara, second, status=409)["code"] == "import_in_progress"
        assert start(web, web.sara, first, status=409)["code"] == "import_started"
        jobs.run_due()
        start(web, web.sara, second)

    def test_a_right_that_ended_before_the_job_ran(self, web):
        found = upload(web, web.sara, text(["Title"], ["A"]))
        start(web, web.sara, found)
        web.sara.is_active = False
        web.sara.save()
        jobs.run_due()
        assert not items(web)
        assert TaskImport.objects.get().counts["failed"] == 1

    @pytest.mark.parametrize("automations", [False, True])
    def test_automations_only_when_asked(self, web, monkeypatch, automations):
        """Also not for the results of formulas, of the new work items and of those above them."""
        formulas = {}
        for name, source in (("Reminder", 'DATEADD({Due date}, -1, "day")'), ("Total", "SUMCHILDREN({Time estimate})")):
            body = {"scope": {"project": str(web.project.id)}, "type": "formula", "name": both(name)}
            made = caller(web.mona)("POST", "fields/", body | {"config": {"source": source}})
            assert made.status_code == 201, made.content
            formulas[name] = f"customproperty_{made.json()['id']}"
        Issue.objects.create(name="Before", project=web.project)
        jobs.run_due()
        seen = set()

        def emit(place, kind, issue_id, detail, **kw):
            seen.add((Issue.all_objects.get(id=issue_id).name, detail.get("key", kind)))

        monkeypatch.setattr(events, "emit", emit)
        rows = [["Title", "Parent", "Due", "Time estimate"], ["Top", "", "2026-05-06", ""], ["Below", "Top", "", "4h"]]
        done = bring(web, web.sara, *rows, ["Hers", "Before", "", "2h"], automations=automations)
        assert done["counts"]["done"] == 3
        expected = {("Top", "created"), ("Top", formulas["Reminder"]), ("Top", formulas["Total"])}
        expected |= {("Before", formulas["Total"])}
        assert (expected <= seen) if automations else not seen
        # What a person does later is heard, with what the formulas make of it.
        seen.clear()
        Issue.objects.filter(id=items(web)["Top"].id).update(target_date=date(2026, 6, 7))
        jobs.run_due()
        assert seen == {("Top", "target_date"), ("Top", formulas["Reminder"])}
        seen.clear()
        undo(web, web.sara, done["id"])
        assert (("Before", formulas["Total"]) in seen) is automations


class TestUndo:
    def test_everything_that_nobody_changed(self, web):
        done = bring(web, web.sara, ["Title", "Parent"], ["A", ""], ["B", "A"], ["C", ""])
        assert done["undo_until"]
        gone = undo(web, web.sara, done["id"])
        assert gone["state"] == "undone" and (gone["counts"]["undone"], gone["counts"]["kept"]) == (3, 0)
        assert not items(web)
        assert refusal(caller(web.sara)("POST", f"{web.path}{done['id']}/undo/")) == (409, "undo_closed")

    def test_what_somebody_changed_stays_with_the_ones_above_it(self, web):
        rows = [["Title", "Parent"], ["Top", ""], ["Renamed", "Top"], ["Commented", ""], ["With others below", ""]]
        done = bring(web, web.sara, *rows, ["Field", ""], ["Alone", ""])
        made = items(web)
        with changes.automatic():
            made["Renamed"].name = "New name"
            made["Renamed"].save()
        IssueComment.objects.create(issue=made["Commented"], project=web.project, comment_html="<p>x</p>")
        Issue.objects.create(name="Hers", project=web.project, parent=made["With others below"])
        field = Field.objects.create(scope_type="project", project=web.project, type="number", name_en="N")
        question = {"field_id": str(field.id), "type": "number", "required": False, "options": [], "config": {}}
        values.set(made["Field"].id, {str(field.id): 5}, [question], check_required=False)
        gone = undo(web, web.sara, done["id"])
        assert set(items(web)) == {"Top", "New name", "Commented", "With others below", "Hers", "Field"}
        assert {item["name"] for item in gone["kept"]} == {"Top", "New name", "Commented", "With others below", "Field"}
        assert gone["counts"]["undone"] == 1

    def test_the_history_that_plane_writes_later_is_no_change(self, web, plane_writes_history):
        with plane_writes_history():
            done = bring(web, web.sara, ["Title", "Assignee"], ["A", ""], ["B", "omar@example.com"])
        made = items(web)
        assert IssueActivity.objects.filter(issue=made["A"], verb="created").exists()
        IssueAssignee.objects.filter(issue=made["B"]).delete()
        gone = undo(web, web.sara, done["id"])
        assert (gone["counts"]["undone"], gone["counts"]["kept"]) == (1, 1)
        assert set(items(web)) == {"B"}

    def test_what_a_relation_field_of_other_work_names_stays(self, web):
        done = bring(web, web.sara, ["Title"], ["Named"], ["Pair 1"], ["Pair 2"], ["Changed"], ["Needed"], ["Gone"])
        made = items(web)
        field = Field.objects.create(scope_type="project", project=web.project, type="relation", name_en="Goes with")
        hers, deleted = (Issue.objects.create(name=name, project=web.project) for name in ("Hers", "Deleted"))
        for one, other in (
            (hers, made["Named"]),
            (deleted, made["Gone"]),
            (made["Pair 1"], made["Pair 2"]),
            (made["Changed"], made["Needed"]),
        ):
            Value.objects.create(field=field, issue=one, value_item=other)
        # As if the import had written these.
        Value.objects.update(updated_at=TaskImportRow.objects.earliest("created_at").created_at)
        Issue.objects.filter(id=deleted.id).update(deleted_at=timezone.now())
        Issue.objects.filter(id=made["Changed"].id).update(priority="high")
        undo(web, web.sara, done["id"])
        assert set(items(web)) == {"Named", "Changed", "Needed", "Hers"}

    def test_the_trace_of_the_rows_stays_until_the_undo_has_run(self, web):
        done = bring(web, web.sara, ["Title"], ["A"])
        assert caller(web.sara)("POST", f"{web.path}{done['id']}/undo/").status_code == 200
        TaskImport.objects.update(finished_at=timezone.now() - timedelta(hours=25))
        Job.objects.filter(kind=work.UNDO).update(run_at=timezone.now() + timedelta(minutes=5))
        Job.objects.filter(kind=work.CLEAN).update(run_at=timezone.now())
        jobs.run_due()
        assert TaskImportRow.objects.count() == 1
        Job.objects.filter(kind=work.UNDO).update(run_at=timezone.now())
        jobs.run_due()
        assert not items(web) and TaskImport.objects.get().state == "undone"
        Job.objects.filter(kind=work.CLEAN).update(run_at=timezone.now())
        jobs.run_due()
        assert not TaskImportRow.objects.exists() and TaskImport.objects.get().file_id is None

    def test_only_for_a_day_and_then_the_file_goes(self, web):
        done = bring(web, web.sara, ["Title"], ["A"])
        one = TaskImport.objects.get()
        name, storage = one.file.asset.name, one.file.asset.storage
        assert storage.exists(name)
        TaskImport.objects.update(finished_at=timezone.now() - timedelta(hours=24))
        assert refusal(caller(web.sara)("POST", f"{web.path}{done['id']}/undo/")) == (409, "undo_closed")
        Job.objects.filter(kind=work.CLEAN).update(run_at=timezone.now())
        jobs.run_due()
        one.refresh_from_db()
        assert one.file_id is None and one.mapping == {} and not TaskImportRow.objects.exists()
        assert not FileAsset.all_objects.filter(entity_type=work.ENTITY_TYPE).exists()
        assert items(web)

    def test_a_file_that_nobody_imported_goes_too(self, web):
        upload(web, web.sara, text(["Title"], ["A"]))
        Job.objects.filter(kind=work.CLEAN).update(run_at=timezone.now())
        jobs.run_due()
        assert not TaskImport.objects.exists() and not FileAsset.all_objects.exists()


class TestWhoMay:
    def test_readers_and_strangers_and_other_people(self, web):
        for person, status, code in ((web.vera, 403, "forbidden"), (web.nour, 404, "not_found")):
            answer = upload(web, person, text(["Title"], ["A"]), status=status)
            assert answer["code"] == code
            assert caller(person)("GET", web.path).status_code == status
        found = upload(web, web.sara, text(["Title"], ["SECRET"]))
        for method, end in (
            ("GET", ""),
            ("POST", "review/"),
            ("POST", "start/"),
            ("POST", "undo/"),
            ("GET", "problems/"),
        ):
            response = caller(web.mona)(method, f"{web.path}{found['id']}/{end}", {} if method == "POST" else None)
            assert refusal(response) == (404, "not_found")
        assert caller(web.mona)("GET", web.path).json()["results"] == []

    def test_an_archived_project(self, web):
        found = upload(web, web.sara, text(["Title"], ["A"]))
        Project.objects.filter(id=web.project.id).update(archived_at=timezone.now())
        upload(web, web.sara, text(["Title"], ["A"]), status=404)
        review(web, web.sara, found, status=404)

    def test_what_is_no_table(self, web):
        assert upload(web, web.sara, b"\xd0\xcf\x11\xe0", "old.xls", status=422)["code"] == "old_excel"
        assert not TaskImport.objects.exists()
        client = Client()
        client.force_login(web.sara)
        assert client.post(f"/api/pz/{web.path}", {}).status_code == 422


def test_states_of_the_project_are_not_touched(web):
    before = set(State.objects.filter(project=web.project).values_list("id", flat=True))
    bring(web, web.sara, ["Title", "Status"], ["A", "Done"])
    assert set(State.objects.filter(project=web.project).values_list("id", flat=True)) == before
