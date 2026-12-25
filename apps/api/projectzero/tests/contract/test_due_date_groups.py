# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's lists of work items grouped and sub-grouped by due date (`target_date:day|week|month|year`),
respecting `OrgSettings.week_starts`, with `None` last and no cross-project leak."""

from datetime import date
from types import SimpleNamespace

import pytest
from django.test import Client

from projectzero.core.models import OrgSettings
from projectzero.items import plane_lists, values
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.org import roles
from projectzero.tests.give import give
from plane.db.models import Cycle, CycleIssue, Issue, Module, ModuleIssue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("views")]

W = "/api/workspaces/northwind/"


@pytest.fixture
def board(workspace, make_user):
    """Project Website with states, dated items spanning weeks/months/years plus an undated item, and a second
    closed project Secret in the same workspace."""
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    secret = Project.objects.create(name="Secret", identifier="SEC", workspace=workspace, network=0)
    todo = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    done = State.objects.create(name="Done", project=project, group="completed", color="#0f0")
    State.objects.create(name="Todo", project=secret, group="unstarted", default=True, color="#000")

    huda = make_user("huda@due.example.com", display_name="huda")
    sara = make_user("sara@due.example.com", display_name="sara")
    give(huda, "manager", {"project": project.id})
    give(sara, "editor", {"project": project.id})
    give(huda, "manager", {"project": secret.id})

    due_dates = {
        "SunJan3": date(2027, 1, 3),  # Sunday
        "FriJan1": date(2027, 1, 1),  # Friday
        "MonDec28": date(2026, 12, 28),  # Monday
        "SunDec27": date(2026, 12, 27),  # Sunday
        "Feb2028": date(2028, 2, 14),
        "Undated": None,
    }
    items = {
        name: Issue.objects.create(
            name=name,
            project=project,
            state=done if name == "FriJan1" else todo,
            target_date=due,
        )
        for name, due in due_dates.items()
    }
    hidden_item = Issue.objects.create(name="Private", project=secret, target_date=date(2031, 7, 19))
    return SimpleNamespace(
        project=project,
        secret=secret,
        todo=todo,
        done=done,
        huda=huda,
        sara=sara,
        items=items,
        hidden_item=hidden_item,
    )


def dropdown(project, name="Size", options=("Small", "Large"), view=None):
    made = Field.objects.create(scope_type="project", project=project, type="dropdown", name_en=name)
    if view:
        FieldRole.objects.create(field=made, role=roles.builtin(view), can_view=True)
    made.choices = {
        label: FieldOption.objects.create(field=made, name_en=label, position=pos) for pos, label in enumerate(options)
    }
    return made


def fill(items, made, answers):
    question = {
        "field_id": str(made.id),
        "type": made.type,
        "required": False,
        "options": [{"id": str(opt.id)} for opt in made.choices.values()],
    }
    for name, raw in answers.items():
        values.set(items[name].id, {str(made.id): raw}, [question], check_required=False)


def get(user, address):
    client = Client(raise_request_exception=False)
    client.force_login(user)
    return client.get(address)


def listed(user, project, query, address=None):
    response = get(user, address or f"{W}projects/{project.id}/issues/?{query}")
    assert response.status_code == 200, response.content
    return response.json()


def groups(results):
    return {group: sorted(row["name"] for row in found["results"]) for group, found in results.items()}


def one(user, project, query, address=None):
    body = listed(user, project, query, address=address)
    return sorted(row["name"] for row in body["results"]), body["total_count"]


class TestGranularities:
    def test_day_month_and_year_ordered_with_none_last(self, board):
        day_body = listed(board.sara, board.project, "group_by=target_date:day")
        assert (day_body["grouped_by"], day_body["sub_grouped_by"]) == ("target_date:day", None)
        assert list(day_body["results"]) == [
            "2026-12-27",
            "2026-12-28",
            "2027-01-01",
            "2027-01-03",
            "2028-02-14",
            "None",
        ]
        assert groups(day_body["results"]) == {
            "2026-12-27": ["SunDec27"],
            "2026-12-28": ["MonDec28"],
            "2027-01-01": ["FriJan1"],
            "2027-01-03": ["SunJan3"],
            "2028-02-14": ["Feb2028"],
            "None": ["Undated"],
        }
        row = day_body["results"]["2027-01-01"]["results"][0]
        assert row["target_date:day"] == "2027-01-01"

        month_body = listed(board.sara, board.project, "group_by=target_date:month")
        assert list(month_body["results"]) == ["2026-12", "2027-01", "2028-02", "None"]
        assert groups(month_body["results"]) == {
            "2026-12": ["MonDec28", "SunDec27"],
            "2027-01": ["FriJan1", "SunJan3"],
            "2028-02": ["Feb2028"],
            "None": ["Undated"],
        }
        assert {k: v["total_results"] for k, v in month_body["results"].items()} == {
            "2026-12": 2,
            "2027-01": 2,
            "2028-02": 1,
            "None": 1,
        }

        year_body = listed(board.sara, board.project, "group_by=target_date:year")
        assert list(year_body["results"]) == ["2026", "2027", "2028", "None"]
        assert groups(year_body["results"]) == {
            "2026": ["MonDec28", "SunDec27"],
            "2027": ["FriJan1", "SunJan3"],
            "2028": ["Feb2028"],
            "None": ["Undated"],
        }

    def test_week_respects_org_settings_week_starts(self, board):
        settings = OrgSettings.get()

        settings.week_starts = 0  # Monday
        settings.save(update_fields=["week_starts"])
        monday = listed(board.sara, board.project, "group_by=target_date:week")["results"]
        assert list(monday) == ["2026-12-21", "2026-12-28", "2028-02-14", "None"]
        assert groups(monday) == {
            "2026-12-21": ["SunDec27"],
            "2026-12-28": ["FriJan1", "MonDec28", "SunJan3"],
            "2028-02-14": ["Feb2028"],
            "None": ["Undated"],
        }

        settings.week_starts = 6  # Sunday
        settings.save(update_fields=["week_starts"])
        sunday = listed(board.sara, board.project, "group_by=target_date:week")["results"]
        assert list(sunday) == ["2026-12-27", "2027-01-03", "2028-02-13", "None"]
        assert groups(sunday) == {
            "2026-12-27": ["FriJan1", "MonDec28", "SunDec27"],
            "2027-01-03": ["SunJan3"],
            "2028-02-13": ["Feb2028"],
            "None": ["Undated"],
        }


class TestCombinations:
    def test_with_state_id_both_directions(self, board):
        by_state = listed(board.sara, board.project, "group_by=state_id&sub_group_by=target_date:month")
        assert (by_state["grouped_by"], by_state["sub_grouped_by"]) == ("state_id", "target_date:month")
        assert groups(by_state["results"][str(board.todo.id)]["results"]) == {
            "2026-12": ["MonDec28", "SunDec27"],
            "2027-01": ["SunJan3"],
            "2028-02": ["Feb2028"],
            "None": ["Undated"],
        }
        assert groups(by_state["results"][str(board.done.id)]["results"]) == {"2027-01": ["FriJan1"]}

        settings = OrgSettings.get()
        settings.week_starts = 0
        settings.save(update_fields=["week_starts"])
        by_week = listed(board.sara, board.project, "group_by=target_date:week&sub_group_by=state_id")
        assert list(by_week["results"]) == ["2026-12-21", "2026-12-28", "2028-02-14", "None"]
        assert groups(by_week["results"]["2026-12-28"]["results"]) == {
            str(board.todo.id): ["MonDec28", "SunJan3"],
            str(board.done.id): ["FriJan1"],
        }

    def test_with_module_both_directions(self, board):
        mod = Module.objects.create(name="Launch", project=board.project)
        for name in ("MonDec28", "FriJan1", "Undated"):
            ModuleIssue.objects.create(module=mod, issue=board.items[name], project=board.project)

        by_mod = listed(board.sara, board.project, "group_by=issue_module__module_id&sub_group_by=target_date:month")
        assert groups(by_mod["results"][str(mod.id)]["results"]) == {
            "2026-12": ["MonDec28"],
            "2027-01": ["FriJan1"],
            "None": ["Undated"],
        }
        assert groups(by_mod["results"]["None"]["results"]) == {
            "2026-12": ["SunDec27"],
            "2027-01": ["SunJan3"],
            "2028-02": ["Feb2028"],
        }

        by_month = listed(board.sara, board.project, "group_by=target_date:month&sub_group_by=issue_module__module_id")
        assert list(by_month["results"]) == ["2026-12", "2027-01", "2028-02", "None"]
        assert groups(by_month["results"]["2026-12"]["results"]) == {
            str(mod.id): ["MonDec28"],
            "None": ["SunDec27"],
        }

    def test_with_custom_field_and_hidden_custom_field(self, board):
        size = dropdown(board.project)
        small = str(size.choices["Small"].id)
        large = str(size.choices["Large"].id)
        fill(board.items, size, {"MonDec28": small, "FriJan1": small, "SunJan3": large})
        key = f"customproperty_{size.id}"

        by_size = listed(board.sara, board.project, f"group_by={key}&sub_group_by=target_date:month")
        assert list(by_size["results"]) == [small, large, "None"]
        assert groups(by_size["results"][small]["results"]) == {
            "2026-12": ["MonDec28"],
            "2027-01": ["FriJan1"],
        }

        by_month = listed(board.sara, board.project, f"group_by=target_date:month&sub_group_by={key}")
        assert list(by_month["results"]) == ["2026-12", "2027-01", "2028-02", "None"]
        assert groups(by_month["results"]["2027-01"]["results"]) == {
            small: ["FriJan1"],
            large: ["SunJan3"],
        }

        secret_field = dropdown(board.project, name="Tier", options=("VIP",), view="manager")
        secret_key = f"customproperty_{secret_field.id}"
        kept = listed(board.sara, board.project, f"group_by=target_date:month&sub_group_by={secret_key}")
        assert (kept["grouped_by"], kept["sub_grouped_by"]) == ("target_date:month", None)
        dropped = listed(board.sara, board.project, f"group_by={secret_key}&sub_group_by=target_date:month")
        assert (dropped["grouped_by"], dropped["sub_grouped_by"]) == (None, None)

    def test_two_due_date_granularities_together(self, board):
        body = listed(board.sara, board.project, "group_by=target_date:year&sub_group_by=target_date:month")
        assert list(body["results"]) == ["2026", "2027", "2028", "None"]
        assert groups(body["results"]["2027"]["results"]) == {
            "2027-01": ["FriJan1", "SunJan3"],
        }


class TestPaginationAndErrors:
    def test_field_group_and_field_sub_group(self, board):
        settings = OrgSettings.get()
        settings.week_starts = 6  # Sunday
        settings.save(update_fields=["week_starts"])

        assert one(board.sara, board.project, "field_group=target_date:day:2027-01-01") == (["FriJan1"], 1)
        assert one(board.sara, board.project, "field_group=target_date:week:2026-12-27") == (
            ["FriJan1", "MonDec28", "SunDec27"],
            3,
        )
        assert one(board.sara, board.project, "field_group=target_date:month:2026-12") == (["MonDec28", "SunDec27"], 2)
        assert one(board.sara, board.project, "field_group=target_date:year:2027") == (["FriJan1", "SunJan3"], 2)
        assert one(board.sara, board.project, "field_group=target_date:month:None") == (["Undated"], 1)

        settings.week_starts = 0  # Monday
        settings.save(update_fields=["week_starts"])
        assert one(board.sara, board.project, "field_group=target_date:week:2026-12-28") == (
            ["FriJan1", "MonDec28", "SunJan3"],
            3,
        )

        size = dropdown(board.project)
        small = str(size.choices["Small"].id)
        fill(board.items, size, {"MonDec28": small, "FriJan1": small})
        assert one(
            board.sara,
            board.project,
            f"field_group=target_date:month:2026-12&field_sub_group=customproperty_{size.id}:{small}",
        ) == (["MonDec28"], 1)
        assert one(
            board.sara,
            board.project,
            "field_group=state_id:ignored&field_sub_group=target_date:month:2027-01",
        ) == (["FriJan1", "SunJan3"], 2)
        assert one(
            board.sara,
            board.project,
            "field_group=target_date:year:2027&field_sub_group=target_date:day:2027-01-03",
        ) == (["SunJan3"], 1)

    @pytest.mark.parametrize(
        "query",
        [
            "field_group=target_date:day:2026-02-30",
            "field_group=target_date:day:2026-12",
            "field_group=target_date:day:soon",
            "field_group=target_date:week:not-a-date",
            "field_group=target_date:month:2026-13",
            "field_group=target_date:month:2026-12-01",
            "field_group=target_date:month:2026-12:extra",
            "field_group=target_date:year:0000",
            "field_group=target_date:year:26",
            "field_group=target_date:year:2026%0A",
            "field_sub_group=target_date:month:bad",
        ],
    )
    def test_invalid_bucket_value_matches_nothing(self, board, query):
        assert one(board.sara, board.project, query) == ([], 0)

    def test_invalid_granularity_key(self, board):
        for bad in ("target_date:quarter", "target_date:foo", "target_date:", "target_date:month%0A"):
            assert get(board.sara, f"{W}projects/{board.project.id}/issues/?group_by={bad}").status_code == 400
            assert (
                get(
                    board.sara, f"{W}projects/{board.project.id}/issues/?group_by=state_id&sub_group_by={bad}"
                ).status_code
                == 400
            )
        assert one(board.sara, board.project, "field_group=target_date:quarter:2026-01") == (
            sorted(board.items),
            len(board.items),
        )
        assert plane_lists.is_group_column("target_date:month", Issue.objects.all()) is False
        assert plane_lists.kept_groups("target_date:month", "target_date:week") == (
            "target_date:month",
            "target_date:week",
        )
        assert plane_lists.group_filters({"field_group": "target_date:month:2027-01"}, "POST") == {}
        assert "issue__id__in" in plane_lists.group_filters(
            {"field_group": "target_date:month:2027-01"}, "GET", prefix="issue__"
        )


class TestIsolationAndOtherLists:
    def test_no_leak_across_projects(self, board):
        for granularity in ("day", "week", "month", "year"):
            body = listed(board.sara, board.project, f"group_by=target_date:{granularity}")
            assert "2031" not in str(list(body["results"]))
            assert (
                b"Private"
                not in get(
                    board.sara, f"{W}projects/{board.project.id}/issues/?group_by=target_date:{granularity}"
                ).content
            )
        assert one(board.sara, board.project, "field_group=target_date:year:2031") == ([], 0)
        assert one(board.sara, board.project, "field_group=target_date:month:2031-07") == ([], 0)
        assert plane_lists.group_values("target_date:month", None) == ["None"]

    def test_cycles_modules_and_archived_issues(self, board):
        cycle = Cycle.objects.create(name="Sprint", project=board.project, owned_by=board.huda)
        module = Module.objects.create(name="Launch", project=board.project)
        other_cycle = Cycle.objects.create(name="Later", project=board.project, owned_by=board.huda)
        for name in ("MonDec28", "Undated"):
            CycleIssue.objects.create(cycle=cycle, issue=board.items[name], project=board.project)
            ModuleIssue.objects.create(module=module, issue=board.items[name], project=board.project)
        CycleIssue.objects.create(cycle=other_cycle, issue=board.items["Feb2028"], project=board.project)
        Issue.objects.filter(id=board.items["FriJan1"].id).update(archived_at=date(2027, 1, 2))
        Issue.objects.filter(id=board.hidden_item.id).update(archived_at=date(2031, 7, 20))

        project_url = f"{W}projects/{board.project.id}/"
        cycle_body = listed(
            board.sara, board.project, None, f"{project_url}cycles/{cycle.id}/cycle-issues/?group_by=target_date:month"
        )
        assert list(cycle_body["results"]) == ["2026-12", "None"]
        assert groups(cycle_body["results"]) == {"2026-12": ["MonDec28"], "None": ["Undated"]}

        assert one(
            board.sara,
            board.project,
            None,
            f"{project_url}cycles/{cycle.id}/cycle-issues/?field_group=target_date:month:None",
        ) == (["Undated"], 1)

        module_body = listed(
            board.sara, board.project, None, f"{project_url}modules/{module.id}/issues/?group_by=target_date:month"
        )
        assert list(module_body["results"]) == ["2026-12", "None"]
        assert groups(module_body["results"]) == {"2026-12": ["MonDec28"], "None": ["Undated"]}

        archived_body = listed(
            board.sara, board.project, None, f"{project_url}archived-issues/?group_by=target_date:month"
        )
        assert list(archived_body["results"]) == ["2027-01", "None"]
        assert groups(archived_body["results"]) == {"2027-01": ["FriJan1"], "None": []}
