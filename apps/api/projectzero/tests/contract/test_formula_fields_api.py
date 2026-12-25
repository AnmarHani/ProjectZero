# SPDX-License-Identifier: AGPL-3.0-only

"""Formula fields as managers define them and as everybody reads them."""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.core import i18n, jobs
from projectzero.core.job_models import Job
from projectzero.items import formulas, item_values, values
from projectzero.items.field_models import Field, Formula, FormulaDep, Value
from projectzero.org import roles
from projectzero.tests.desk import both, caller, desk, refusal  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("formulas")]


@pytest.fixture
def web(workspace, make_user):
    """The project Website: Huda manages it and Sara works in it. Omar runs the organization."""
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    people = {name: make_user(f"{name}@web.example.com") for name in ("huda", "sara", "omar")}
    for name, role in (("huda", "manager"), ("sara", "editor")):
        give(people[name], role, {"project": project.id})
    give(people["omar"], "admin", ORG)
    return SimpleNamespace(project=project, place={"project": str(project.id)}, **people)


def define(web, name, type="number", status=201, user=None, **body):
    body = {"scope": web.place, "type": type, "name": both(name), **body}
    response = caller(user or web.huda)("POST", "fields/", body)
    assert response.status_code == status, response.content
    return response.json()


def formula(web, name, source, status=201, **body):
    return define(web, name, "formula", status, config={"source": source}, **body)


def change(web, field, status=200, **body):
    response = caller(web.huda)("PATCH", f"fields/{field['id']}/", body)
    assert response.status_code == status, response.content
    return response.json()


def item(web, parent=None, **raw):
    """A work item of Website with these values, by the names of their fields."""
    made = Issue.objects.create(name="Item", project=web.project, parent=parent)
    if raw:
        put(made, raw)
    return made


def put(made, raw):
    by_name = {field.name_en: field for field in Field.objects.filter(name_en__in=raw)}
    questions = [
        {"field_id": str(field.id), "type": field.type, "required": False, "options": [], "config": field.config}
        for field in by_name.values()
    ]
    values.set(made.id, {str(by_name[name].id): value for name, value in raw.items()}, questions, check_required=False)


def result(made, name):
    """`(value, error)` as stored."""
    row = Value.objects.filter(issue=made, field__name_en=name).first()
    if row is None:
        return None, ""
    return row.value_number or row.value_text or row.value_date or row.value_bool, row.error


def read(user, made):
    response = caller(user)("POST", "items/values/read/", {"ids": [str(made.id)]})
    assert response.status_code == 200, response.content
    names = {str(id): name for id, name in Field.objects.values_list("id", "name_en")}
    return {names[id]: value for id, value in response.json()["values"][str(made.id)].items()}


def run_jobs():
    Job.objects.filter(state="queued").update(run_at=timezone.now() - timedelta(seconds=1))
    jobs.run_due(seconds=30)
    assert not Job.objects.exclude(last_error="").exists(), list(Job.objects.values_list("kind", "last_error"))


def check(user, place, source, **body):
    response = caller(user)("POST", "formulas/check/", {"scope": place, "source": source, **body})
    return response


class TestDefine:
    @pytest.mark.feature("formulas")
    def test_a_formula_field_shows_its_formula_and_result_type(self, web):
        hours = define(web, "Hours")
        rate = define(web, "Rate", "money", config={"currency": "SAR"})
        cost = formula(web, "Cost", "{Hours} * {Rate}")
        assert cost["type"] == "formula"
        assert cost["config"] == {
            "source": "{Hours} * {Rate}",
            "source_ids": f"{{#{hours['id']}}} * {{#{rate['id']}}}",
            "result_type": "money:SAR",
            "currency": "SAR",
        }
        assert cost["required"] is False
        stored = Formula.objects.get(field=cost["id"])
        assert (stored.result_type, stored.uses_today, stored.uses_children) == ("money:SAR", False, False)
        assert FormulaDep.objects.filter(formula_field=cost["id"]).count() == 2

    @pytest.mark.feature("formulas")
    def test_the_formula_follows_a_renamed_field(self, web):
        hours = define(web, "Hours")
        cost = formula(web, "Cost", "{Hours} * 2")
        change(web, hours, name=both("Hours worked", "الساعات"))
        config = change(web, cost)["config"]
        assert config["source"] == "{Hours worked} * 2"
        assert config["source_ids"] == f"{{#{hours['id']}}} * 2"

    @pytest.mark.feature("formulas")
    def test_editor_can_resave_ambiguous_fields_and_builtins_by_id(self, web):
        hours = define(web, "Hours")
        total = formula(web, "Total", "{Hours} + {Estimate}")
        define(web, "Hours")
        define(web, "Estimate")
        response = caller(web.huda)("GET", f"fields/?manage=1&place=%7B%22project%22%3A%22{web.project.id}%22%7D")
        current = next(row for row in response.json()["results"] if row["id"] == total["id"])
        assert current["config"]["source"] == "{Hours} + {Estimate}"
        source = current["config"]["source_ids"]
        assert source == f"{{#{hours['id']}}} + {{#estimate}}"
        change(web, total, config={"source": source})
        reads = FormulaDep.objects.filter(formula_field_id=total["id"])
        assert reads.filter(dep_field_id=hours["id"]).exists() and reads.filter(dep_builtin="estimate").exists()

    @pytest.mark.feature("formulas")
    def test_problems_are_said_with_where_they_are(self, web):
        define(web, "Hours")
        response = caller(web.huda)(
            "POST",
            "fields/",
            {"scope": web.place, "type": "formula", "name": both("Cost"), "config": {"source": "{Hourz} + 1"}},
        )
        assert response.status_code == 422
        answer = response.json()
        assert answer["details"]["fields"] == {"config": "formula_problems"}
        [problem] = answer["details"]["problems"]
        assert (problem["code"], problem["from"], problem["to"]) == ("unknown_field", 0, 7)
        assert "Hourz" in problem["message"]
        assert not Field.objects.filter(name_en="Cost").exists()

    def test_a_formula_needs_a_text(self, web):
        answer = formula(web, "Cost", "  ", status=422)
        assert answer["details"]["fields"] == {"config": "no_formula"}

    def test_nothing_is_typed_into_a_formula(self, web):
        answer = formula(web, "Cost", "1 + 1", status=422, default=5)
        assert answer["details"]["fields"] == {"default": "computed"}

    def test_only_the_formula_is_changed_when_it_is_given(self, web):
        cost = formula(web, "Cost", "1 + 1")
        assert change(web, cost, name=both("Total"))["config"]["source"] == "1 + 1"
        assert change(web, cost, config={"source": "2 * 3"})["config"]["source"] == "2 * 3"

    @pytest.mark.feature("formulas")
    def test_a_loop_is_refused_and_named(self, web):
        a = formula(web, "A", "1")
        formula(web, "B", "{A} * 2")
        answer = change(web, a, status=422, config={"source": "{B} + 1"})
        [problem] = answer["details"]["problems"]
        assert problem["code"] == "makes_a_loop"
        assert "A, B" in problem["message"] or "B, A" in problem["message"]
        assert "A, B" in i18n.t("formulas.problem.makes_a_loop", "en", names="A, B")

    def test_reading_itself_is_refused(self, web):
        a = formula(web, "A", "1")
        answer = change(web, a, status=422, config={"source": "{A} + 1"})
        assert [problem["code"] for problem in answer["details"]["problems"]] == ["refers_to_itself"]

    def test_a_department_has_no_formulas(self, web, desk):  # noqa: F811
        give(web.omar, ["dept.types.manage"], {"department": desk.it.id})
        response = caller(web.omar)(
            "POST",
            "fields/",
            {"scope": {"department": str(desk.it.id)}, "type": "formula", "name": both("X"), "config": {"source": "1"}},
        )
        assert response.status_code == 422, response.content
        assert response.json()["details"]["fields"] == {"type": "formula_not_here"}

    def test_a_formula_that_becomes_a_number_forgets_its_formula(self, web):
        define(web, "Hours")
        cost = formula(web, "Cost", "{Hours} * 2")
        change(web, cost, type="number")
        assert not Formula.objects.exists() and not FormulaDep.objects.exists()


class TestCalculate:
    @pytest.mark.feature("formulas")
    def test_the_result_is_there_when_the_value_is_saved(self, web):
        define(web, "Hours")
        define(web, "Rate", "money", config={"currency": "SAR"})
        formula(web, "Cost", "{Hours} * {Rate}")
        made = item(web, Hours="3", Rate="12.50")
        assert result(made, "Cost") == (Decimal("37.50"), "")
        put(made, {"Hours": "4"})
        assert result(made, "Cost") == (Decimal("50.00"), "")
        assert read(web.sara, made)["Cost"] == "50.00"

    @pytest.mark.feature("formulas")
    def test_a_formula_reads_another_formula(self, web):
        define(web, "Hours")
        formula(web, "Double", "{Hours} * 2")
        formula(web, "Label", 'IF({Double} > 5, "Long", "Short")')
        made = item(web, Hours="2")
        assert result(made, "Label") == ("Short", "")
        put(made, {"Hours": "3"})
        assert (result(made, "Double"), result(made, "Label")) == ((Decimal(6), ""), ("Long", ""))

    def test_existing_items_get_a_result_in_a_job(self, web):
        define(web, "Hours")
        made = [item(web, Hours=str(hours)) for hours in (1, 2, 3)]
        formula(web, "Double", "{Hours} * 2")
        assert result(made[0], "Double") == (None, "")
        run_jobs()
        assert [result(each, "Double")[0] for each in made] == [2, 4, 6]

    def test_the_batches_carry_on(self, web, monkeypatch):
        monkeypatch.setattr(formulas, "BATCH", 2)
        define(web, "Hours")
        made = [item(web, Hours="1") for _ in range(5)]
        formula(web, "Double", "{Hours} * 2")
        run_jobs()
        assert all(result(each, "Double")[0] == 2 for each in made)

    @pytest.mark.feature("formulas")
    def test_an_empty_input_or_a_division_by_zero_gives_no_value(self, web):
        define(web, "Hours")
        define(web, "Done")
        formula(web, "Rate", "{Done} / {Hours}")
        made = item(web, Done="3")
        assert result(made, "Rate") == (None, "")
        assert read(web.sara, made) == {"Done": "3"}
        put(made, {"Hours": "0"})
        assert result(made, "Rate") == (None, "divide_by_zero")
        assert read(web.sara, made) == {
            "Done": "3",
            "Hours": "0",
            "Rate": {"error": "divide_by_zero", "message": i18n.t("formulas.result.divide_by_zero", "en")},
        }
        assert item_values.read_for(web.sara.id, [made.id]) == values.read([made.id])
        assert set(values.read([made.id])[made.id].values()) == {"3", "0"}
        put(made, {"Hours": "2"})
        assert result(made, "Rate") == (Decimal("1.5"), "")
        assert read(web.sara, made)["Rate"] == "1.5"

    @pytest.mark.feature("formulas")
    def test_a_parent_adds_up_its_sub_items(self, web):
        define(web, "Hours")
        formula(web, "Total", "SUMCHILDREN({Hours})")
        parent = item(web)
        first = item(web, parent=parent, Hours="2")
        item(web, parent=parent, Hours="5")
        run_jobs()
        assert result(parent, "Total") == (Decimal(7), "")
        put(first, {"Hours": "10"})
        run_jobs()
        assert result(parent, "Total") == (Decimal(15), "")

    @pytest.mark.feature("formulas")
    def test_built_in_inputs(self, web):
        formula(web, "Span", "DAYS({Due date}, {Start date})")
        made = item(web)
        Issue.objects.filter(id=made.id).update(start_date=date(2027, 1, 3), target_date=date(2027, 1, 10))
        formulas.recalculate(made.id)
        assert result(made, "Span") == (Decimal(7), "")

    @pytest.mark.feature("formulas")
    def test_formulas_with_today_run_again_at_midnight_on_open_items(self, web):
        formula(web, "Age", "DAYS(TODAY(), {Start date})")
        assert Job.objects.filter(kind="items.formulas_today").count() == 1
        workspace = web.project.workspace
        State.objects.create(name="Todo", group="unstarted", project=web.project, workspace=workspace, default=True)
        done = State.objects.create(name="Done", group="completed", project=web.project, workspace=workspace)
        open_item, closed = item(web), item(web)
        Issue.objects.filter(id=open_item.id).update(start_date=date.today() - timedelta(days=4))
        Issue.objects.filter(id=closed.id).update(start_date=date.today() - timedelta(days=4), state=done)
        Job.objects.filter(kind__in=("items.formula_changed", "items.changed")).delete()
        run_jobs()
        assert result(open_item, "Age") == (Decimal(4), "")
        assert result(closed, "Age") == (None, "")
        assert Job.objects.filter(kind="items.formulas_today", state="queued").count() == 1

    def test_a_deleted_input_makes_the_result_stale(self, web):
        hours = define(web, "Hours")
        formula(web, "Double", "{Hours} * 2")
        made = item(web, Hours="2")
        caller(web.huda)("DELETE", f"fields/{hours['id']}/?confirm=1")
        run_jobs()
        assert result(made, "Double") == (None, "stale")


class TestWhoSees:
    @pytest.mark.feature("custom_fields")
    def test_a_formula_that_reads_a_restricted_field_is_restricted(self, web):
        managers = str(roles.builtin("manager").id)
        define(web, "Salary", view_roles=[managers])
        define(web, "Hours")
        formula(web, "Pay", "{Salary} * {Hours}")
        formula(web, "Hours twice", "{Hours} * 2")
        made = item(web, Salary="100", Hours="2")
        listed = caller(web.sara)("GET", f"fields/?place=%7B%22project%22%3A%22{web.project.id}%22%7D").json()
        assert {row["name"]["label"] for row in listed["results"]} == {"Hours", "Hours twice"}
        assert set(read(web.sara, made)) == {"Hours", "Hours twice"}
        assert set(read(web.huda, made)) == {"Salary", "Hours", "Pay", "Hours twice"}

    def test_nobody_types_into_a_formula(self, web):
        cost = formula(web, "Cost", "1 + 1")
        made = item(web)
        response = caller(web.huda)("PUT", f"items/{made.id}/values/", {cost["id"]: "5"})
        assert response.status_code == 422
        assert response.json()["details"]["fields"] == {cost["id"]: "not_editable"}


class TestCheckWhileTyping:
    @pytest.mark.feature("formulas")
    def test_problems_type_and_a_sample_result(self, web):
        define(web, "Hours")
        made = item(web, Hours="4")
        answer = check(web.huda, web.place, "{Hours} * 3", sample_item=str(made.id)).json()
        assert answer == {
            "ok": True,
            "result_type": "number",
            "sample_result": {"value": "12", "error": "", "message": ""},
            "errors": [],
        }
        answer = check(web.huda, web.place, "{Hours} *").json()
        assert answer["ok"] is False and answer["result_type"] is None
        assert len(answer["errors"]) == 1 and answer["errors"][0]["message"]

    def test_a_sample_without_a_value_says_why(self, web):
        define(web, "Hours")
        made = item(web, Hours="0")
        answer = check(web.huda, web.place, "1 / {Hours}", sample_item=str(made.id)).json()
        assert answer["sample_result"] == {
            "value": None,
            "error": "divide_by_zero",
            "message": i18n.t("formulas.result.divide_by_zero", "en"),
        }

    def test_only_who_manages_the_fields_may_check(self, web):
        assert refusal(check(web.sara, web.place, "1 + 1")) == (404, "not_found")

    def test_a_field_that_a_manager_may_not_see_is_unknown(self, web, make_user):
        managers = str(roles.builtin("manager").id)
        define(web, "Salary", view_roles=[managers])
        lead = make_user("lead@web.example.com")
        give(lead, ["project.read", "project.fields.manage"], {"project": web.project.id})
        answer = check(lead, web.place, "{Salary} * 2").json()
        assert [error["code"] for error in answer["errors"]] == ["unknown_field"]

    def test_no_sample_from_an_item_that_the_manager_may_not_open(self, web, workspace):
        other = Project.objects.create(name="Other", identifier="OTH", workspace=workspace, network=0)
        hidden = Issue.objects.create(name="Secret", project=other)
        answer = check(web.huda, web.place, "1 + 1", sample_item=str(hidden.id)).json()
        assert answer["ok"] is True and answer["sample_result"] is None

    def test_the_field_being_changed_may_not_read_itself(self, web):
        a = formula(web, "A", "1")
        answer = check(web.huda, web.place, "{A} + 1", field_id=a["id"]).json()
        assert [error["code"] for error in answer["errors"]] == ["refers_to_itself"]
