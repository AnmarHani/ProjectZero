# SPDX-License-Identifier: AGPL-3.0-only

"""Contract tests for formula check privacy, functions catalogue and restricted-field surfaces."""

import uuid
from types import SimpleNamespace

import pytest
from django.test import Client

from projectzero.core import i18n
from projectzero.ins import cards
from projectzero.items import query
from projectzero.items.field_models import Field
from projectzero.items.formula.functions import FUNCTIONS
from projectzero.items.formula.kinds import BUILTINS
from projectzero.items.formula.problems import FIELD
from projectzero.org import roles
from projectzero.tests.desk import both, caller, refusal
from projectzero.tests.give import give
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("formulas")]


@pytest.fixture
def web(workspace, make_user):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    other = Project.objects.create(name="Secret", identifier="SEC", workspace=workspace, network=0)
    State.objects.create(name="Todo", group="unstarted", project=project, workspace=workspace, default=True)
    State.objects.create(name="Todo", group="unstarted", project=other, workspace=workspace, default=True)
    huda = make_user("huda@check.example.com")
    sara = make_user("sara@check.example.com")
    lead = make_user("lead@check.example.com")
    ar_user = make_user("lina@check.example.com", language="ar")
    give(huda, "manager", {"project": project.id})
    give(sara, "editor", {"project": project.id})
    give(lead, ["project.read", "project.fields.manage"], {"project": project.id})
    give(ar_user, "editor", {"project": project.id})
    return SimpleNamespace(
        workspace=workspace,
        project=project,
        other=other,
        place={"project": str(project.id)},
        huda=huda,
        sara=sara,
        lead=lead,
        ar_user=ar_user,
    )


def define(web, name, field_type="number", **body):
    response = caller(web.huda)("POST", "fields/", {"scope": web.place, "type": field_type, "name": both(name), **body})
    assert response.status_code == 201, response.content
    return response.json()


def plane_get(user, path):
    client = Client(raise_request_exception=False)
    client.force_login(user)
    response = client.get(path)
    assert response.status_code == 200, response.content
    return response.json()


def test_sample_item_no_access_matches_missing_id(web):
    hidden = Issue.objects.create(name="Confidential", project=web.other, workspace=web.workspace)
    closed_answer = caller(web.huda)(
        "POST", "formulas/check/", {"scope": web.place, "source": "1 + 1", "sample_item": str(hidden.id)}
    )
    missing_answer = caller(web.huda)(
        "POST", "formulas/check/", {"scope": web.place, "source": "1 + 1", "sample_item": str(uuid.uuid4())}
    )
    assert closed_answer.status_code == missing_answer.status_code == 200
    assert closed_answer.content == missing_answer.content
    assert closed_answer.json()["sample_result"] is None


def test_hidden_field_matches_unknown_field(web):
    managers = str(roles.builtin("manager").id)
    define(web, "Salary", view_roles=[managers])
    hidden = caller(web.lead)("POST", "formulas/check/", {"scope": web.place, "source": "{Salary} * 2"}).json()
    unknown = caller(web.lead)("POST", "formulas/check/", {"scope": web.place, "source": "{NonExistent} * 2"}).json()
    assert [e["code"] for e in hidden["errors"]] == ["unknown_field"]
    assert [e["code"] for e in unknown["errors"]] == ["unknown_field"]
    assert hidden["sample_result"] is None and unknown["sample_result"] is None


def test_a_failed_formula_is_localized_only_on_the_screen_that_reads_values(web):
    hours = define(web, "Hours")
    rate = define(web, "Rate", "formula", config={"source": "1 / {Hours}"})
    renamed = caller(web.huda)("PATCH", f"fields/{hours['id']}/", {"name": both("Hours", "الساعات")})
    assert renamed.status_code == 200
    path = f"fields/?place=%7B%22project%22%3A%22{web.project.id}%22%7D"
    listed = caller(web.ar_user)("GET", path).json()["results"]
    config = next(row["config"] for row in listed if row["id"] == rate["id"])
    assert config["source"] == "1 / {الساعات}"
    assert config["source_ids"] == rate["config"]["source_ids"]
    item = Issue.objects.create(name="Item", project=web.project, workspace=web.workspace)
    saved = caller(web.sara)("PUT", f"items/{item.id}/values/", {hours["id"]: "0"})
    assert saved.json()["values"] == {hours["id"]: "0"}
    for user, locale in ((web.sara, "en"), (web.ar_user, "ar")):
        found = caller(user)("POST", "items/values/read/", {"ids": [str(item.id)]}).json()["values"]
        assert found[str(item.id)] == {
            hours["id"]: "0",
            rate["id"]: {"error": "divide_by_zero", "message": i18n.t("formulas.result.divide_by_zero", locale)},
        }


def test_a_restricted_input_hides_its_formula_source_and_failure(web):
    salary = define(web, "Salary", view_roles=[str(roles.builtin("manager").id)])
    rate = define(web, "Rate", "formula", config={"source": "1 / {Salary}"})
    item = Issue.objects.create(name="Item", project=web.project, workspace=web.workspace)
    assert caller(web.huda)("PUT", f"items/{item.id}/values/", {salary["id"]: "0"}).status_code == 200
    path = f"fields/?place=%7B%22project%22%3A%22{web.project.id}%22%7D"
    for user in (web.sara, web.lead):
        assert caller(user)("GET", path).json()["results"] == []
        found = caller(user)("POST", "items/values/read/", {"ids": [str(item.id)]}).json()["values"]
        assert found == {str(item.id): {}}
    managed = caller(web.lead)("GET", path + "&manage=1").json()["results"]
    assert next(row["config"] for row in managed if row["id"] == rate["id"]) == {"result_type": "number"}
    updated = caller(web.lead)("PATCH", f"fields/{rate['id']}/", {"name": both("Renamed")})
    assert updated.json()["config"] == {"result_type": "number"}
    visible = caller(web.huda)("GET", path).json()["results"]
    assert next(row["config"] for row in visible if row["id"] == rate["id"]) == rate["config"]
    found = caller(web.huda)("POST", "items/values/read/", {"ids": [str(item.id)]}).json()["values"]
    assert found[str(item.id)][rate["id"]]["error"] == "divide_by_zero"


def test_functions_catalogue_in_english_and_arabic(web):
    anon = Client()
    assert anon.get("/api/pz/formulas/functions/").status_code == 401

    expected_fns = [name for name, spec in FUNCTIONS.items() if FIELD in spec.dialects]
    for user in (web.sara, web.ar_user):
        response = caller(user)("GET", "formulas/functions/")
        assert response.status_code == 200, response.content
        body = response.json()
        assert [row["name"] for row in body["functions"]] == expected_fns
        assert all(row["signature"] and row["help"] and row["example"] for row in body["functions"])
        assert [row["key"] for row in body["built_ins"]] == list(BUILTINS)
        assert all(row["name"] and row["type"] for row in body["built_ins"])


def test_three_field_loop_refused(web):
    a = define(web, "A", "formula", config={"source": "1"})
    define(web, "B", "formula", config={"source": "{A} + 1"})
    define(web, "C", "formula", config={"source": "{B} + 1"})
    response = caller(web.huda)("PATCH", f"fields/{a['id']}/", {"config": {"source": "{C} + 1"}})
    assert response.status_code == 422
    [problem] = response.json()["details"]["problems"]
    assert problem["code"] == "makes_a_loop"
    assert all(name in problem["message"] for name in ("A", "B", "C"))


def test_restricted_formula_behaves_like_restricted_field_on_every_surface(web):
    managers = str(roles.builtin("manager").id)
    salary = define(web, "Salary", view_roles=[managers])
    bonus = define(web, "Bonus", "formula", config={"source": "{Salary} * 0.1"})
    flag = define(web, "High bonus", "formula", config={"source": "{Bonus} > 10"})
    first = Issue.objects.create(name="First", project=web.project, workspace=web.workspace)
    second = Issue.objects.create(name="Second", project=web.project, workspace=web.workspace)
    caller(web.huda)("PUT", f"items/{first.id}/values/", {salary["id"]: "50"})
    caller(web.huda)("PUT", f"items/{second.id}/values/", {salary["id"]: "500"})

    bonus_key = f"customproperty_{bonus['id']}"
    flag_key = f"customproperty_{flag['id']}"
    base = f"/api/workspaces/{web.workspace.slug}/projects/{web.project.id}/issues/"

    # 1. Read of item values
    vals = caller(web.sara)("POST", "items/values/read/", {"ids": [str(first.id), str(second.id)]}).json()["values"]
    assert bonus["id"] not in vals[str(first.id)] and flag["id"] not in vals[str(first.id)]
    assert (
        bonus["id"]
        in caller(web.huda)("POST", "items/values/read/", {"ids": [str(first.id)]}).json()["values"][str(first.id)]
    )

    # 2. Fields list column metadata
    listed = caller(web.sara)("GET", f"fields/?place=%7B%22project%22%3A%22{web.project.id}%22%7D").json()["results"]
    assert {row["id"] for row in listed}.isdisjoint({salary["id"], bonus["id"], flag["id"]})

    # 3. Filter
    filtered, ignored = query.apply(
        Issue.objects.filter(project=web.project), {f"{bonus_key}__gte": "10"}, web.sara.id, web.project.id
    )
    assert ignored == [f"{bonus_key}__gte"]
    assert set(filtered.values_list("name", flat=True)) == {"First", "Second"}

    # 4. Sort (does not reorder for member)
    sorted_sara = [row["name"] for row in plane_get(web.sara, f"{base}?order_by=-{bonus_key}")["results"]]
    default_sara = [row["name"] for row in plane_get(web.sara, base)["results"]]
    assert sorted_sara == default_sara
    sorted_huda = [row["name"] for row in plane_get(web.huda, f"{base}?order_by=-{bonus_key}")["results"]]
    assert sorted_huda == ["Second", "First"]

    # 5. Group (dropped for member, grouped for manager)
    grouped_sara = plane_get(web.sara, f"{base}?group_by={flag_key}")
    assert grouped_sara["grouped_by"] is None
    grouped_huda = plane_get(web.huda, f"{base}?group_by={flag_key}")
    assert grouped_huda["grouped_by"] == flag_key

    # 6. Dashboard card
    spec = {"source": "work_items", "measures": [{"fn": "sum", "key": bonus_key}]}
    assert cards.compute("number", spec, web.sara.id)["error"]["code"] == "field_unavailable"
    assert cards.compute("number", spec, web.huda.id)["total"]["values"] == ["55"]

    # Lifting restriction opens the formula across all surfaces.
    lifted = caller(web.huda)("PATCH", f"fields/{salary['id']}/", {"view_roles": []})
    assert lifted.status_code == 200, lifted.content
    assert (
        bonus["id"]
        in caller(web.sara)("POST", "items/values/read/", {"ids": [str(first.id)]}).json()["values"][str(first.id)]
    )
    listed_after = caller(web.sara)("GET", f"fields/?place=%7B%22project%22%3A%22{web.project.id}%22%7D").json()[
        "results"
    ]
    assert {bonus["id"], flag["id"]} <= {row["id"] for row in listed_after}
    filtered_after, ignored_after = query.apply(
        Issue.objects.filter(project=web.project), {f"{bonus_key}__gte": "10"}, web.sara.id, web.project.id
    )
    assert ignored_after == []
    assert list(filtered_after.values_list("name", flat=True)) == ["Second"]
    assert [row["name"] for row in plane_get(web.sara, f"{base}?order_by=-{bonus_key}")["results"]] == [
        "Second",
        "First",
    ]
    assert plane_get(web.sara, f"{base}?group_by={flag_key}")["grouped_by"] == flag_key
    assert cards.compute("number", spec, web.sara.id)["total"]["values"] == ["55"]


def test_project_formula_may_read_org_field_but_not_other_project(web):
    org_field = Field.objects.create(scope_type="organization", type="number", name_en="Multiplier")
    other_field = Field.objects.create(scope_type="project", project=web.other, type="number", name_en="Other only")
    ok = caller(web.huda)(
        "POST",
        "fields/",
        {"scope": web.place, "type": "formula", "name": both("Scaled"), "config": {"source": "{Multiplier} * 2"}},
    )
    assert ok.status_code == 201, ok.content
    assert org_field.id

    bad = caller(web.huda)(
        "POST",
        "fields/",
        {"scope": web.place, "type": "formula", "name": both("Leak"), "config": {"source": "{Other only} * 2"}},
    )
    assert bad.status_code == 422
    assert [p["code"] for p in bad.json()["details"]["problems"]] == ["unknown_field"]
    assert other_field.id

    # Non-manager gets 404 on check.
    assert refusal(caller(web.sara)("POST", "formulas/check/", {"scope": web.place, "source": "1"})) == (
        404,
        "not_found",
    )
