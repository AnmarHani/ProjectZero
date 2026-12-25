# SPDX-License-Identifier: AGPL-3.0-only

"""Contract tests for card data & preview endpoints, access isolation, filter/notice privacy and starters."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from projectzero.core.models import OrgSettings
from projectzero.ins import cards, dashboard_pdf, drill
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.items import values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import roles
from projectzero.proj.budget_models import Budget, Expense, Rate
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give, take
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("dashboards", "custom_fields", "security"),
]


def _set_val(issue, field, raw):
    q = {"field_id": str(field.id), "type": field.type, "required": False, "options": [], "config": field.config}
    values.set(issue.id, {str(field.id): raw}, [q], check_required=False)


@pytest.fixture
def org(workspace, make_user):
    """Two projects with identical items. Sara is manager of A, Omar is member of A, Huda is in both, Dana in none."""
    proj_a = Project.objects.create(name="Project A", identifier="PRJA", workspace=workspace, network=0)
    proj_b = Project.objects.create(name="Project B", identifier="PRJB", workspace=workspace, network=0)
    state_a = State.objects.create(name="Todo", project=proj_a, group="unstarted", default=True, color="#60646C")
    state_b = State.objects.create(name="Todo", project=proj_b, group="unstarted", default=True, color="#60646C")

    sara = make_user("sara@example.com", display_name="Sara")
    omar = make_user("omar@example.com", display_name="Omar")
    huda = make_user("huda@example.com", display_name="Huda")
    dana = make_user("dana@example.com", display_name="Dana")
    only_b = make_user("onlyb@example.com", display_name="OnlyB")

    give(sara, "manager", {"project": proj_a.id})
    give(omar, "editor", {"project": proj_a.id})
    give(huda, "editor", {"project": proj_a.id})
    give(huda, "editor", {"project": proj_b.id})
    give(only_b, "editor", {"project": proj_b.id})

    score = Field.objects.create(scope_type="organization", type="number", name_en="Score", name_ar="النقاط")
    salary = Field.objects.create(scope_type="project", project=proj_a, type="number", name_en="Salary")
    FieldRole.objects.create(field=salary, role=roles.builtin("manager"), can_view=True)

    # Same 3 items in each project (2 with score, 1 empty).
    for proj, state, assignee in ((proj_a, state_a, omar), (proj_b, state_b, only_b)):
        for idx, (prio, val, sal) in enumerate((("high", "10", "500"), ("high", "30", "1500"), ("low", None, "200"))):
            item = Issue.objects.create(name=f"{proj.identifier}-{idx}", project=proj, state=state, priority=prio)
            IssueAssignee.objects.create(issue=item, assignee=assignee, project=proj, workspace=workspace)
            if val is not None:
                _set_val(item, score, val)
            if proj == proj_a:
                _set_val(item, salary, sal)

    call = {name: caller(user) for name, user in (("Sara", sara), ("Omar", omar), ("Huda", huda), ("Dana", dana))}
    return SimpleNamespace(
        proj_a=proj_a,
        proj_b=proj_b,
        state_a=state_a,
        state_b=state_b,
        sara=sara,
        omar=omar,
        huda=huda,
        dana=dana,
        only_b=only_b,
        score=score,
        salary=salary,
        call=call,
    )


def test_unassigned_presets_respect_removed_assignments_and_project_visibility(org):
    for project in (org.proj_a, org.proj_b):
        assignment = IssueAssignee.objects.filter(project=project).first()
        assignment.delete()

    def count(viewer, empty):
        spec = {
            "source": "work_items",
            "measures": [{"fn": "count"}],
            "filters": {"and": [{"state_group__in": "unstarted"}, {"assignee_id__isnull": empty}]},
        }
        result = org.call[viewer]("POST", "dashboards/preview/", {"kind": "number", "spec": spec}).json()
        assert result["error"] is None
        return result["total"]["count"]

    assert count("Omar", True) == 1
    assert count("Omar", False) == 2
    assert count("Huda", True) == 2
    assert count("Dana", True) == 0


def test_access_isolation_and_viewer_in_none_gets_zeros(org):
    """Two projects with the same items; a viewer in one sees only that project's numbers; a viewer in none gets
    zeros and scope_notice=True, not an error."""
    spec_all = {
        "source": "work_items",
        "measures": [{"fn": "avg", "key": f"customproperty_{org.score.id}"}],
        "group_by": {"key": "priority"},
    }
    spec_pinned_a = spec_all | {"filters": {"project_id": str(org.proj_a.id)}}

    as_omar = org.call["Omar"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_all}).json()
    as_omar_a = org.call["Omar"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_pinned_a}).json()
    as_huda = org.call["Huda"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_all}).json()
    as_dana = org.call["Dana"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_all}).json()

    assert as_omar["error"] is None
    assert as_omar["groups"] == as_omar_a["groups"]
    assert (
        as_omar["total"]
        == as_omar_a["total"]
        == {
            "values": ["20"],
            "combined": None,
            "empty_count": 1,
            "count": 3,
        }
    )
    assert as_omar["scope_notice"] is True
    assert as_omar_a["scope_notice"] is False

    # Huda sees both projects (6 items, 2 empty).
    assert as_huda["total"]["count"] == 6
    assert as_huda["total"]["empty_count"] == 2

    # Dana is in no project: built-in cards answer zeros and scope_notice=True (not an error); custom fields are hidden.
    assert as_dana["error"]["code"] == "field_unavailable"
    dana_grouped = org.call["Dana"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "bar",
            "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "priority"}},
        },
    ).json()
    assert dana_grouped["error"] is None
    assert dana_grouped["groups"] == []
    assert dana_grouped["total"] == {"values": [0], "combined": None, "empty_count": 0, "count": 0}
    assert dana_grouped["scope_notice"] is True

    dana_count = org.call["Dana"](
        "POST",
        "dashboards/preview/",
        {"kind": "number", "spec": {"source": "work_items", "measures": [{"fn": "count"}]}},
    ).json()
    assert dana_count["error"] is None
    assert dana_count["total"] == {"values": [0], "combined": None, "empty_count": 0, "count": 0}
    assert dana_count["scope_notice"] is True


def test_no_leaks_through_counts_groups_or_empty_count(org):
    """Grouped by project_id or assignees__id: hidden projects and people only in them never appear, not even with 0."""
    by_project = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "bar",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "sum", "key": f"customproperty_{org.score.id}"}],
                "group_by": {"key": "project_id"},
            },
        },
    ).json()
    assert [g["key"] for g in by_project["groups"]] == [str(org.proj_a.id)]
    assert by_project["groups"][0]["empty_count"] == 1
    assert str(org.proj_b.id) not in str(by_project)
    assert "Project B" not in str(by_project)

    by_assignee = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "bar",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "group_by": {"key": "assignees__id"},
            },
        },
    ).json()
    assert [g["key"] for g in by_assignee["groups"]] == [str(org.omar.id)]
    assert "OnlyB" not in str(by_assignee)


def test_no_leaks_through_restricted_field_filters_or_measures(org):
    """Filter on a manager-only field is ignored for a member; measure on it returns the exact same field_unavailable
    body as a made-up UUID."""
    restricted_filter = {f"customproperty_{org.salary.id}__gte": "1000"}
    base = {"source": "work_items", "measures": [{"fn": "count"}]}

    as_omar_filtered = org.call["Omar"](
        "POST", "dashboards/preview/", {"kind": "number", "spec": base | {"filters": restricted_filter}}
    ).json()
    as_omar_plain = org.call["Omar"]("POST", "dashboards/preview/", {"kind": "number", "spec": base}).json()
    as_sara_filtered = org.call["Sara"](
        "POST", "dashboards/preview/", {"kind": "number", "spec": base | {"filters": restricted_filter}}
    ).json()

    assert as_omar_filtered["ignored"] == [f"customproperty_{org.salary.id}__gte"]
    assert as_omar_filtered["total"] == as_omar_plain["total"]
    assert as_omar_filtered["total"]["values"] == [3]
    assert as_sara_filtered["ignored"] == []
    assert as_sara_filtered["total"]["values"] == [1]

    # Measure on restricted field vs made-up UUID: identical error body (ignoring computed_at).
    made_up = uuid.uuid4()
    restricted_measure = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "number",
            "spec": {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{org.salary.id}"}]},
        },
    ).json()
    fake_measure = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "number",
            "spec": {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{made_up}"}]},
        },
    ).json()
    assert restricted_measure["error"] == {
        "code": "field_unavailable",
        "message": "A field this card uses is not available. Choose another field.",
    }
    assert {k: v for k, v in restricted_measure.items() if k != "computed_at"} == {
        k: v for k, v in fake_measure.items() if k != "computed_at"
    }


def test_scope_notice_never_depends_on_hidden_project_data(org):
    """scope_notice is equal when the hidden project has 0 items and when it has 100 items."""
    spec_all = {"source": "work_items", "measures": [{"fn": "count"}]}
    spec_pinned_a = spec_all | {"filters": {"project_id": str(org.proj_a.id)}}
    spec_mixed = spec_all | {"filters": {"project_id__in": f"{org.proj_a.id},{org.proj_b.id}"}}

    Issue.all_objects.filter(project=org.proj_b).delete()
    with_zero = [
        org.call["Omar"]("POST", "dashboards/preview/", {"kind": "number", "spec": s}).json()["scope_notice"]
        for s in (spec_all, spec_pinned_a, spec_mixed)
    ]

    Issue.objects.bulk_create(
        Issue(name=f"Hidden {n}", project=org.proj_b, workspace=org.proj_b.workspace, state=org.state_b)
        for n in range(100)
    )
    with_hundred = [
        org.call["Omar"]("POST", "dashboards/preview/", {"kind": "number", "spec": s}).json()["scope_notice"]
        for s in (spec_all, spec_pinned_a, spec_mixed)
    ]

    assert with_zero == with_hundred == [True, False, True]


def test_saved_card_data_combines_all_three_filter_trees_and_hides_private_dashboards(org):
    """POST /dashboards/{id}/cards/{card}/data/ applies dashboard + card + visit filters, returns 200 Result,
    and returns the single 404 body for dashboards the caller cannot see."""
    made = org.call["Sara"](
        "POST", "dashboards/", {"name": {"en": "Work", "ar": "العمل"}, "starter": "work_items"}
    ).json()
    board_id = made["id"]
    assert (
        org.call["Sara"](
            "PATCH", f"dashboards/{board_id}/", {"filters": {"project_id": str(org.proj_a.id)}}
        ).status_code
        == 200
    )

    # All three starter cards compute cleanly with 200 and no error.
    for card in made["cards"]:
        ans = org.call["Sara"]("POST", f"dashboards/{board_id}/cards/{card['id']}/data/", {"filters": {}})
        assert ans.status_code == 200
        body = ans.json()
        assert body["error"] is None, card["title"]
        assert body["scope_notice"] is False

    # Card filter (priority=high) + visit filter (score>=20) -> only the single item with score 30 matches.
    card_resp = org.call["Sara"](
        "POST",
        f"dashboards/{board_id}/cards/",
        {
            "kind": "number",
            "title": "High big",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "sum", "key": f"customproperty_{org.score.id}"}],
                "filters": {"priority": "high"},
            },
            "layout": {"x": 0, "y": 6, "w": 4, "h": 2},
        },
    ).json()
    res = org.call["Sara"](
        "POST",
        f"dashboards/{board_id}/cards/{card_resp['id']}/data/",
        {"filters": {f"customproperty_{org.score.id}__gte": "20"}},
    )
    assert res.status_code == 200
    assert res.json()["total"]["values"] == ["30"]
    assert res.json()["total"]["count"] == 1

    # Stranger gets the exact same 404 body for a private dashboard as for a non-existent one.
    there = org.call["Dana"]("POST", f"dashboards/{board_id}/cards/{card_resp['id']}/data/", {"filters": {}})
    nowhere = org.call["Dana"]("POST", f"dashboards/{uuid.uuid4()}/cards/{card_resp['id']}/data/", {"filters": {}})
    assert (there.status_code, there.content) == (nowhere.status_code, nowhere.content)
    assert refusal(there) == (404, "not_found")

    # Preview stores nothing.
    before_cards = Card.objects.count()
    preview = org.call["Sara"](
        "POST",
        "dashboards/preview/",
        {"kind": "number", "spec": {"source": "work_items", "measures": [{"fn": "count"}]}, "filters": {}},
    )
    assert preview.status_code == 200
    assert preview.json()["total"]["values"] == [3]
    assert Card.objects.count() == before_cards


def test_more_kinds_use_the_same_viewer_scope(org):
    def preview(user, kind, **options):
        return org.call[user](
            "POST", "dashboards/preview/", {"kind": kind, "spec": {"source": "work_items", **options}}
        ).json()

    for user, count in [("Huda", 6), ("Omar", 3), ("Dana", 0)]:
        tasks = preview(user, "task_list", limit=5)
        assert tasks["error"] is None
        assert tasks["total"]["count"] == count
        assert len(tasks["rows"]) == min(count, 5)
        assert tasks["more"] == (count > 5)
        if user == "Omar":
            assert {(r["place"], r["status"]) for r in tasks["rows"]} == {("Project A", "Todo")}
            assert all(r["assignees"] == ["Omar"] for r in tasks["rows"])
        goal = preview(user, "goal", target=4, measures=[{"fn": "count"}])
        assert goal["total"]["values"] == [count]
        assert goal["share"] == min(1, count / 4)
        calendar = preview(user, "calendar", date_key="created_at")
        assert calendar["total"]["count"] == count == sum(calendar["days"].values())


def test_calendar_and_task_list_save_drill_and_export(org):
    call = org.call["Sara"]
    board = call("POST", "dashboards/", {"name": {"en": "Calendar"}}).json()
    root = f"dashboards/{board['id']}/cards/"

    def save(kind, **options):
        saved = call(
            "POST",
            root,
            {
                "kind": kind,
                "title": kind,
                "spec": {"source": "work_items", **options},
                "layout": {"x": 0, "y": 0, "w": 6, "h": 4},
            },
        )
        assert saved.status_code == 201, saved.content
        return root + saved.json()["id"] + "/"

    Issue.objects.filter(priority="high").update(target_date="2028-02-29")
    Issue.objects.filter(priority="low").update(target_date="2028-03-01")
    month = save("calendar", date_key="target_date")
    result = call("POST", month + "data/?month=2028-02", {}).json()
    assert result["from"] == "2028-02-01" and result["to"] == "2028-02-29"
    assert result["days"] == {"2028-02-29": 2}
    assert call("POST", month + "data/?month=2028-13", {}).json()["error"]["code"] == "bad_spec"
    drill = call("POST", month + "items/", {"group": {"key": "2028-02-29"}}).json()
    assert len(drill["results"]) == 2
    assert all(row["priority"] == "high" for row in drill["results"])
    assert b"2028-02-29" in call("GET", month + "data.csv?month=2028-02").content
    tasks = save("task_list", columns=["name", "due"], sort="due")
    result = call("POST", tasks + "data/", {}).json()
    assert [row["due"] for row in result["rows"]] == ["2028-02-29", "2028-02-29", "2028-03-01"]
    csv = call("GET", tasks + "data.csv").content.decode("utf-8-sig")
    assert "2028-02-29" in csv and "PRJB" not in csv


@pytest.mark.feature("dashboards")
def test_project_progress_and_due_work_stay_scoped_at_local_midnight(org, monkeypatch):
    now = datetime(2027, 1, 5, 21, 15, tzinfo=UTC)
    monkeypatch.setattr("projectzero.ins.cards.timezone", SimpleNamespace(now=lambda: now))
    settings = OrgSettings.get()
    settings.timezone = "Asia/Riyadh"
    settings.save()
    open_items = "backlog,unstarted,started,blocked"
    project = org.proj_a
    done, cancelled = [
        State.objects.create(name=group, group=group, color="#60646C", project=project)
        for group in ("completed", "cancelled")
    ]
    first, second, other = Issue.objects.filter(project=project).order_by("sequence_id")
    Issue.objects.filter(pk=first.pk).update(target_date=now.date())
    Issue.objects.filter(pk=second.pk).update(target_date=now.date(), state=done)
    Issue.objects.filter(pk=other.pk).update(target_date=now.date(), state=cancelled)
    Issue.objects.filter(project=org.proj_b).update(target_date=now.date())

    def preview(key, measure, states, viewer="Omar"):
        spec = {
            "source": "work_items",
            "group_by": {"key": key},
            "filters": {"state_group__in": states},
            "measures": [{"fn": "count"}, {"fn": "sum", "key": measure}],
        }
        response = org.call[viewer]("POST", "dashboards/preview/", {"kind": "table", "spec": spec})
        assert response.status_code == 200, response.json()
        return response.json()

    def portfolio():
        return preview("project_id", "completed_items", open_items + ",completed")

    def workload():
        return preview("assignees__id", "overdue_items", open_items)

    [row] = portfolio()["groups"]
    assert row["label"] == "Project A" and row["values"] == [2, "1"]
    [row] = workload()["groups"]
    assert row["label"] == "Omar" and row["values"] == [1, "1"]
    Issue.objects.filter(pk=second.pk).update(state=org.state_a, target_date=now.date() + timedelta(days=1))
    assert portfolio()["total"]["values"] == [2, "0"]
    assert workload()["total"]["values"] == [2, "1"]
    Issue.objects.filter(pk=first.pk).update(target_date=None)
    assert workload()["total"]["values"] == [2, "0"]
    IssueAssignee.objects.create(issue=first, assignee=org.sara, project=project, workspace=project.workspace)
    result = workload()
    assert result["total"]["count"] == 2
    assert {g["label"]: g["values"][0] for g in result["groups"]} == {"Sara": 1, "Omar": 2}
    assert preview("project_id", "overdue_items", open_items, "Dana")["groups"] == []


@pytest.mark.feature("dashboards")
def test_portfolio_files_and_details_drop_revoked_projects(org):
    report = Dashboard.objects.create(owner=org.omar, name_en="Visible delivery")
    spec = {
        "source": "work_items",
        "group_by": {"key": "project_id"},
        "measures": [{"fn": "count"}, {"fn": "sum", "key": "completed_items"}],
    }
    card = Card.objects.create(
        dashboard=report, title="Projects", kind="table", spec=spec, layout={"x": 0, "y": 0, "w": 6, "h": 4}
    )

    def exports():
        response = org.call["Omar"]("GET", f"dashboards/{report.pk}/cards/{card.pk}/data.csv")
        assert response.status_code == 200
        return (
            response.content.decode("utf-8-sig"),
            str(dashboard_pdf.build(org.omar, report, size="A4", orientation="portrait", filters={})),
        )

    grant = give(org.omar, "editor", {"project": org.proj_b.pk})
    for text in exports():
        assert "Project A" in text and "Project B" in text
    group = {"key": str(org.proj_b.pk)}
    assert len(drill.list_items("table", spec, org.omar.pk, group=group)["results"]) == 3
    take(grant)
    for text in exports():
        assert "Project A" in text and "Project B" not in text
    assert drill.list_items("table", spec, org.omar.pk, group=group)["results"] == []


def _budget_report(currency="USD"):
    return {
        "source": "project_budgets",
        "currency": currency,
        "measures": [{"fn": "sum", "key": key} for key in ("budget_amount", "spent_amount")],
        "group_by": {"key": "project_id"},
    }


def test_money_access_must_cover_every_project_in_a_budget_report(org):
    day = datetime.now(UTC).date() - timedelta(days=2)
    Budget.objects.create(project=org.proj_a, amount="5100.00", currency="USD")
    Budget.objects.create(project=org.proj_b, amount="9887.00", currency="USD")
    Expense.objects.create(project=org.proj_a, amount="25.50", currency="USD", note="Private memo", spent_on=day)
    Rate.objects.create(project=org.proj_a, user=org.omar, amount="60", currency="USD", starts_on=day)
    task = Issue.objects.filter(project=org.proj_a).first()
    TimeEntry.objects.create(issue=task, user=org.omar, minutes=75, entry_date=day)
    TimeEntry.objects.create(issue=task, user=org.omar, minutes=60, entry_date=day - timedelta(days=1))
    TimeEntry.objects.create(issue=task, user=org.omar, minutes=600, entry_date=day, started_at=datetime.now(UTC))
    report = Dashboard.objects.create(owner=org.huda, name_en="Project budgets")
    spec = _budget_report()
    card = Card.objects.create(
        dashboard=report, title="Budgets", kind="table", spec=spec, layout={"x": 0, "y": 0, "w": 6, "h": 4}
    )

    def downloads():
        response = org.call["Huda"]("GET", f"dashboards/{report.pk}/cards/{card.pk}/data.csv")
        assert response.status_code == 200
        alias = org.call["Huda"]("GET", f"dashboards/{report.pk}/cards/{card.pk}/data.csv/")
        assert alias.status_code == 200 and alias.content == response.content
        return response.content.decode("utf-8-sig"), str(
            dashboard_pdf.build(org.huda, report, size="A4", orientation="portrait", filters={})
        )

    def data():
        return cards.compute("table", spec, org.huda.id)

    assert data()["total"]["count"] == 0
    grant = give(org.huda, ["project.money.read"], {"project": org.proj_a.pk})
    found = data()
    assert found["error"] is None
    assert found["total"]["values"] == ["5100.00", "100.50"]
    assert [m["unit"] for m in found["measures"]] == ["USD", "USD"]
    assert found["total"]["count"] == 1 and "1" in found["report_note"]
    assert [row["label"] for row in found["groups"]] == ["Project A"]
    rows = drill.list_items("table", spec, org.huda.pk)["results"]
    assert len(rows) == 1 and rows[0]["unpriced_entries"] == 1 and rows[0]["name"] == "Project A"
    assert "Private memo" not in str(rows)
    assert not drill.list_items("table", spec, org.huda.pk, group={"key": str(org.proj_b.pk)})["results"]
    for text in downloads():
        assert "Project A" in text and "Project B" not in text and "Private memo" not in text
        assert "100.50" in text and "9887" not in text and "hourly rate" in text
    take(grant)
    assert data()["total"]["count"] == 0 and "report_note" not in data()
    assert not drill.list_items("table", spec, org.huda.pk)["results"]
    for text in downloads():
        assert "Project A" not in text and "5100" not in text and "100.50" not in text


def test_budget_currency_cannot_be_overridden_in_the_visit_filters_or_the_drill(org):
    give(org.sara, "manager", {"project": org.proj_b.id})
    Budget.objects.create(project=org.proj_a, amount="2.125", currency="KWD")
    Budget.objects.create(project=org.proj_b, amount="25", currency="JPY")
    tree = {"or": [{"project_id": str(project.id)} for project in [org.proj_a, org.proj_b]]}
    spec = _budget_report("KWD")
    kwd = cards.compute("table", spec, org.sara.id, tree)
    assert kwd["total"]["values"] == ["2.125", "0.000"]
    assert cards.compute("table", _budget_report("JPY"), org.sara.id, tree)["total"]["values"] == ["25", "0"]
    assert not drill.list_items("table", spec, org.sara.id, tree, group={"key": str(org.proj_b.id)})["results"]
    assert cards.compute("table", spec, org.sara.id, {"project_id": str(org.proj_b.id)})["total"]["count"] == 0
    assert cards.compute("table", spec | {"combine": "subtract"}, org.sara.id)["total"]["combined"] == "2.125"
    for invalid in ["kwd", None, "", "KWD,JPY", 123]:
        assert cards.compute("table", spec | {"currency": invalid}, org.sara.id)["error"]["code"] == "bad_spec"
    assert cards.compute("table", _budget_report(), org.sara.id)["total"]["count"] == 0
