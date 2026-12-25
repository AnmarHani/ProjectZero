# SPDX-License-Identifier: AGPL-3.0-only

"""Every custom-field lookup and type, formulas with errors, money and relations."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from projectzero.core.errors import Invalid
from projectzero.core.models import OrgSettings
from projectzero.items import query, values
from projectzero.items.field_models import Field, FieldOption, Value
from projectzero.org import changes
from projectzero.org.models import Department
from projectzero.tests.give import give
from plane.db.models import FileAsset, Issue, Project, State

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("views")]


@pytest.fixture
def board(workspace, make_user):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    other = Project.objects.create(name="Secret", identifier="SEC", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    State.objects.create(name="Todo", project=other, group="unstarted", default=True, color="#000")
    sara = make_user("sara@example.com")
    omar = make_user("omar@example.com")
    give(sara, "editor", {"project": project.id})
    give(omar, "editor", {"project": project.id})
    items = {name: Issue.objects.create(name=name, project=project) for name in ("Hit", "Miss", "Empty")}
    secret_item = Issue.objects.create(name="Hidden", project=other)
    return SimpleNamespace(project=project, other=other, sara=sara, omar=omar, items=items, secret=secret_item)


def make_field(board, type, *, options=(), config=None):
    made = Field.objects.create(
        scope_type="project", project=board.project, type=type, name_en=f"{type} field", config=config or {}
    )
    made.choices = {
        name: FieldOption.objects.create(field=made, name_en=name, position=pos) for pos, name in enumerate(options)
    }
    return made


def put(board, made, answers):
    question = {
        "field_id": str(made.id),
        "type": made.type,
        "required": False,
        "config": made.config,
        "options": [{"id": str(opt.id)} for opt in made.choices.values()],
    }
    for name, raw in answers.items():
        values.set(board.items[name].id, {str(made.id): raw}, [question], check_required=False)


def run(board, tree):
    qs, ignored = query.apply(Issue.objects.filter(project=board.project), tree, board.sara.id, board.project.id)
    return set(qs.values_list("name", flat=True)), ignored


def k(made, lookup):
    return f"customproperty_{made.id}__{lookup}"


class TestEveryTypeAndLookup:
    @pytest.mark.parametrize(
        ("kind", "hit", "miss", "lookup", "wanted"),
        [
            ("text", "Alpha-1", "Beta-2", "exact", "Alpha-1"),
            ("text", "Alpha-1", "Beta-2", "icontains", "pha"),
            ("link", "https://example.com/a", "https://example.com/b", "exact", "https://example.com/a"),
            ("link", "https://example.com/a", "https://example.com/b", "icontains", "/a"),
            ("email", "sara@example.com", "omar@example.com", "icontains", "sara"),
            ("phone", "+962 6 500 0000", "+962 6 500 0001", "exact", "+962 6 500 0000"),
            ("long_text", "Needs budget review", "All clear", "icontains", "budget"),
            ("number", "25", "5", "exact", "25"),
            ("number", "25", "5", "gt", "20"),
            ("number", "25", "5", "gte", "25"),
            ("number", "5", "25", "lt", "10"),
            ("number", "5", "25", "lte", "5"),
            ("number", "25", "5", "range", "20,30"),
            ("rating", 4, 2, "gte", "4"),
            ("progress", 80, 20, "range", "50,100"),
            ("date", "2026-05-10", "2026-05-01", "exact", "2026-05-10"),
            ("date", "2026-05-10", "2026-05-01", "gte", "2026-05-05"),
            ("date", "2026-05-01", "2026-05-10", "lte", "2026-05-05"),
            ("date", "2026-05-10", "2026-05-01", "range", "2026-05-08,2026-05-12"),
            ("datetime", "2026-05-10T12:00:00Z", "2026-05-01T12:00:00Z", "exact", "2026-05-10"),
            ("datetime", "2026-05-10T12:00:00Z", "2026-05-01T12:00:00Z", "range", "2026-05-09,2026-05-11"),
        ],
    )
    def test_scalar_lookups_and_isnull(self, board, kind, hit, miss, lookup, wanted):
        made = make_field(board, kind)
        put(board, made, {"Hit": hit, "Miss": miss})
        assert run(board, {k(made, lookup): wanted}) == ({"Hit"}, [])
        assert run(board, {k(made, "isnull"): "true"}) == ({"Empty"}, [])
        assert run(board, {k(made, "isnull"): "false"}) == ({"Hit", "Miss"}, [])

    def test_money_ignores_currency_and_trailing_zeros(self, board):
        budget = make_field(board, "money", config={"currency": "SAR"})
        put(board, budget, {"Hit": "10", "Miss": "9.50"})
        for raw in ("10", "10.00", "10.000"):
            assert run(board, {k(budget, "gte"): raw}) == ({"Hit"}, [])
            assert run(board, {k(budget, "exact"): raw}) == ({"Hit"}, [])

    def test_dropdown_and_labels_including_not_around_in(self, board):
        dd = make_field(board, "dropdown", options=("Low", "High"))
        put(board, dd, {"Hit": str(dd.choices["High"].id), "Miss": str(dd.choices["Low"].id)})
        assert run(board, {k(dd, "in"): str(dd.choices["High"].id)}) == ({"Hit"}, [])

        tags = make_field(board, "labels", options=("Red", "Blue", "Green"))
        ids = {n: str(o.id) for n, o in tags.choices.items()}
        put(board, tags, {"Hit": [ids["Red"], ids["Blue"]], "Miss": [ids["Green"]]})
        assert run(board, {k(tags, "in"): f"{ids['Red']},{ids['Blue']}"}) == ({"Hit"}, [])
        assert run(board, {k(tags, "in"): ids["Red"]}) == ({"Hit"}, [])
        assert run(board, {"not": {k(tags, "in"): ids["Red"]}}) == ({"Miss", "Empty"}, [])

    def test_checkbox(self, board):
        done = make_field(board, "checkbox")
        put(board, done, {"Hit": True, "Miss": False})
        assert run(board, {k(done, "exact"): "true"}) == ({"Hit"}, [])
        assert run(board, {k(done, "exact"): "false"}) == ({"Miss", "Empty"}, [])

    def test_person_and_tokens(self, board):
        owner = make_field(board, "person")
        put(board, owner, {"Hit": str(board.sara.id), "Miss": str(board.omar.id)})
        assert run(board, {k(owner, "in"): "@me"}) == ({"Hit"}, [])
        assert run(board, {k(owner, "in"): str(board.omar.id)}) == ({"Miss"}, [])

    def test_several_people(self, board):
        team = make_field(board, "people")
        put(board, team, {"Hit": [str(board.omar.id), str(board.sara.id)], "Miss": [str(board.omar.id)]})
        assert run(board, {k(team, "in"): "@me"}) == ({"Hit"}, [])
        assert run(board, {k(team, "in"): str(board.omar.id)}) == ({"Hit", "Miss"}, [])
        assert run(board, {"not": {k(team, "in"): "@me"}}) == ({"Miss", "Empty"}, [])
        assert run(board, {k(team, "isnull"): True}) == ({"Empty"}, [])

    def test_department(self, board):
        with changes.automatic():
            it, hr = (Department.objects.create(code=code, name_en=code) for code in ("IT", "HR"))
        where = make_field(board, "department")
        put(board, where, {"Hit": str(it.id), "Miss": str(hr.id)})
        assert run(board, {k(where, "in"): str(it.id)}) == ({"Hit"}, [])
        assert run(board, {k(where, "in"): f"{it.id},{hr.id}"}) == ({"Hit", "Miss"}, [])
        assert run(board, {k(where, "isnull"): True}) == ({"Empty"}, [])

    def test_relation_respects_visibility(self, board):
        rel = make_field(board, "relation")
        put(board, rel, {"Hit": str(board.items["Empty"].id), "Miss": str(board.secret.id)})
        assert run(board, {k(rel, "in"): str(board.items["Empty"].id)}) == ({"Hit"}, [])
        # Caller cannot open `secret`, so matching by its ID finds nothing.
        assert run(board, {k(rel, "in"): str(board.secret.id)}) == (set(), [])

    def test_file_isnull(self, board):
        doc = make_field(board, "file")
        asset = FileAsset.objects.create(
            workspace=board.project.workspace,
            project=board.project,
            issue=board.items["Hit"],
            entity_type="ISSUE_ATTACHMENT",
            asset="a.pdf",
            is_uploaded=True,
        )
        put(board, doc, {"Hit": str(asset.id)})
        assert run(board, {k(doc, "isnull"): "false"}) == ({"Hit"}, [])
        assert run(board, {k(doc, "isnull"): "true"}) == ({"Miss", "Empty"}, [])

    def test_formula_error_row_counts_as_null(self, board):
        calc = make_field(board, "formula", config={"expression": "1/0", "result_type": "number"})
        Value.objects.create(issue=board.items["Hit"], field=calc, computed=True, value_number=12)
        Value.objects.create(issue=board.items["Miss"], field=calc, computed=True, error="divide_by_zero")
        assert run(board, {k(calc, "isnull"): "true"}) == ({"Miss", "Empty"}, [])
        assert run(board, {k(calc, "isnull"): "false"}) == ({"Hit"}, [])
        assert run(board, {k(calc, "gte"): "10"}) == ({"Hit"}, [])

    def test_wrong_value_and_wrong_lookup_are_refused(self, board):
        num = make_field(board, "number")
        with pytest.raises(Invalid) as bad_val:
            query.check({k(num, "gte"): "abc"}, board.sara.id, board.project.id)
        assert bad_val.value.details["code"] == "invalid_filterset"

        with pytest.raises(Invalid) as bad_lookup:
            query.check({k(num, "icontains"): "10"}, board.sara.id, board.project.id)
        assert bad_lookup.value.details["code"] == "invalid_filter_field"

    def test_matches_helper_and_timezone_datetime(self, board):
        settings = OrgSettings.get()
        settings.timezone = "Asia/Riyadh"
        settings.save(update_fields=["timezone"])
        when = make_field(board, "datetime")
        put(board, when, {"Hit": datetime(2025, 12, 31, 22, 30, tzinfo=UTC).isoformat()})
        assert query.matches(board.items["Hit"].id, {k(when, "exact"): "2026-01-01"}, board.sara.id)
        assert not query.matches(board.items["Hit"].id, {k(when, "exact"): "2025-12-31"}, board.sara.id)
