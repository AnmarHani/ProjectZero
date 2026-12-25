# SPDX-License-Identifier: AGPL-3.0-only

"""What a template's content may hold before it is published ("The payload, format 1")."""

import copy
import re
from pathlib import Path

import pytest

from projectzero.core.i18n import catalogue

from projectzero.proj.tpl import payload
from projectzero.proj.tpl.payload import NewerFormat, counts, upgrade, validate

pytestmark = [pytest.mark.unit, pytest.mark.feature("templates")]


def example():
    """The example of the design, with the IT contact it names among its variables."""
    return {
        "format": 1,
        "kind": "work_item",
        "variables": [
            {"key": "employee", "type": "text", "name": {"en": "Employee", "ar": "الموظف"}, "required": True},
            {"key": "first_day", "type": "date", "name": {"en": "First day"}, "default": {"rule": "TODAY + 2 weeks"}},
            {"key": "buddy", "type": "person", "name": {"en": "Buddy", "ar": "الزميل المرافق"}},
            {"key": "it_contact", "type": "person", "name": {"ar": "مسؤول التقنية"}},
            {"key": "laptop", "type": "yes_no", "name": {"en": "Needs a laptop"}, "default": True},
            {
                "key": "place",
                "type": "choice",
                "name": {"en": "Works from"},
                "options": [{"key": "office", "name": {"en": "Office"}}, {"key": "remote", "name": {"en": "Remote"}}],
            },
            {"key": "notes", "type": "long_text", "name": {"en": "Notes"}},
            {"key": "budget", "type": "money", "currency": "SAR", "name": {"en": "Budget"}, "default": "1250.50"},
        ],
        "items": [
            {
                "n": 1,
                "parent": None,
                "title": "Onboard {{employee}}",
                "description_html": "<p>First day: {{first_day}}</p><p>{{notes}}</p>",
                "type": None,
                "state": {"group": "unstarted"},
                "priority": "medium",
                "assignees": [{"role": "creator"}],
                "labels": [{"name": "Onboarding", "color": "#0B6B6B"}, {"var": "place"}],
                "start": "{{first_day}} - 1 week",
                "due": "{{first_day}} + 1 month",
                "estimate": None,
                "fields": {},
                "only_when": None,
                "cycle": None,
                "modules": [],
            },
            {
                "n": 2,
                "parent": 1,
                "title": "Order a laptop for {{employee}}",
                "assignees": [{"var": "it_contact"}],
                "due": 'ONWORKDAY({{first_day}} - 5 working days, "previous")',
                "only_when": {"var": "laptop", "is": True},
                "labels": [{"var": "laptop", "name": "Hardware"}],
            },
            {
                "n": 3,
                "parent": 1,
                "title": "Walk {{employee}} through the first week, due {{#2.due}}",
                "assignees": [{"var": "buddy"}],
                "start": "{{first_day}}",
                "due": "{{#2.due}} + 1 week",
                "only_when": {"var": "place", "is": "office"},
                "priority": {"var": "place"},
            },
        ],
        "links": [{"from": 2, "to": 3, "type": "FS", "lag_days": 0}],
        "cycles": [],
        "modules": [],
        "project": None,
    }


def codes(content, kind="work_item"):
    return [(problem.at, problem.code) for problem in validate(content, kind)]


def test_the_example_of_the_design_may_be_published():
    assert validate(example(), "work_item") == []
    assert counts(example()) == {"variables": 8, "items": 3, "links": 1, "cycles": 0, "modules": 0}


@pytest.mark.parametrize(
    ("change", "kind", "found"),
    [
        (lambda p: p.update(format=2), "work_item", [("format", "newer_format")]),
        (lambda p: p.update(format="1"), "work_item", [("format", "unreadable")]),
        (lambda p: None, "cycle", [("kind", "wrong_kind")]),
        (lambda p: p.update(items={}), "work_item", [("items", "unreadable")]),
        (lambda p: p["items"][0].update(title="x" * 1_000_001), "work_item", [("", "too_big")]),
    ],
)
def test_what_cannot_be_read_stops_the_check(change, kind, found):
    content = example()
    change(content)
    assert codes(content, kind) == found


def test_variables_have_a_key_once_a_name_and_a_kind():
    content = example()
    variables = content["variables"]
    variables[0]["key"] = "Employee"
    variables[2]["key"] = "first_day"
    variables[3]["name"] = {"en": " ", "ar": ""}
    variables[4]["type"] = "boolean"
    variables[7].pop("currency")
    variables[5]["options"].append({"key": "office", "name": {"en": "Again"}})
    content["items"] = content["links"] = []
    assert codes(content) == [
        ("variables.0.key", "variable_key"),
        ("variables.2.key", "variable_key_twice"),
        ("variables.3.name", "needs_name"),
        ("variables.4.type", "variable_type"),
        ("variables.5.options.2.key", "option_key_twice"),
        ("variables.7.currency", "needs_currency"),
    ]


@pytest.mark.parametrize(
    ("index", "default", "code"),
    [
        (0, 3, "bad_default"),
        (4, "yes", "bad_default"),
        (5, "home", "bad_default"),
        (7, "lots", "bad_default"),
        (1, "2027-01-01", "bad_default"),
        (1, {"rule": "{{employee}}"}, "rule_needs_date"),
        (1, {"rule": "START + 3 days"}, None),
        (1, {"rule": "{{#2.due}}"}, "default_reads_only_today"),
    ],
)
def test_a_starting_value_fits_its_variable(index, default, code):
    content = example()
    content["variables"][index]["default"] = default
    assert [found for _, found in codes(content)] == ([code] if code else [])


def test_a_choice_needs_its_options_or_where_they_come_from():
    content = example()
    content["variables"][5].pop("options")
    content["items"][2].pop("only_when")
    assert codes(content) == [("variables.5.options", "needs_options")]
    content["variables"][5]["options_from"] = "priority"
    assert codes(content) == []
    content["variables"][5]["options_from"] = {"field": "not an id"}
    assert codes(content) == [("variables.5.options_from", "unreadable")]


def test_a_text_names_only_what_the_template_holds():
    content = example()
    first = content["items"][0]
    first["title"] = "Onboard {{employe}} on {{#7.due}} in {{cycle1.start}}"
    first["description_html"] = "{{notes}}"
    content["items"][1]["title"] = "{{notes}}"
    assert codes(content) == [
        ("items.0.title", "unknown_variable"),
        ("items.0.title", "unknown_item"),
        ("items.0.title", "unknown_cycle"),
        ("items.1.title", "long_text_in_title"),
    ]


def test_each_part_of_a_work_item_is_checked():
    content = example()
    item = content["items"][1]
    item.update(
        state={"group": "doing"},
        priority="soon",
        assignees=[{"var": "employee"}, {"user": "x"}, {"role": "lead"}],
        labels=[{"var": "notes"}, {"name": "", "color": "red"}],
        estimate=3,
        fields={"not-an-id": 1},
        only_when={"var": "laptop", "is": "yes"},
        cycle=1,
        modules=[2],
    )
    content["items"][2]["only_when"] = {"var": "place", "is": "moon"}
    content["items"][2]["parent"] = 9
    assert codes(content) == [
        ("items.1.state", "bad_state"),
        ("items.1.priority", "bad_priority"),
        ("items.1.assignees.0", "wrong_variable"),
        ("items.1.assignees.1", "bad_person"),
        ("items.1.assignees.2", "bad_person"),
        ("items.1.labels.0", "wrong_variable"),
        ("items.1.labels.1.name", "needs_text"),
        ("items.1.labels.1.color", "bad_color"),
        ("items.1.estimate", "unreadable"),
        ("items.1.fields.not-an-id", "unreadable"),
        ("items.1.only_when.is", "unknown_option"),
        ("items.1.cycle", "unknown_cycle"),
        ("items.1.modules.0", "unknown_module"),
        ("items.2.parent", "unknown_item"),
        ("items.2.only_when.is", "unknown_option"),
    ]


def test_numbers_are_given_once_and_levels_go_five_deep():
    content = example()
    content["items"][2]["n"] = 2
    assert ("items.2.n", "number_twice") in codes(content)
    deep = example()
    deep["links"] = []
    deep["items"] = [{"n": n, "parent": n - 1 or None, "title": f"Level {n}"} for n in range(1, 7)]
    assert codes(deep) == [("items.5.parent", "too_many_levels")]
    deep["items"] = deep["items"][:5]
    assert codes(deep) == []


def test_a_rule_problem_keeps_where_it_is_in_the_rule():
    content = example()
    content["items"][0]["due"] = "{{first_day}} + {{employee}}"
    [problem] = validate(content, "work_item")
    assert problem.at == "items.0.due" and problem.rule is not None
    found = problem.as_json("en")
    assert set(found) == {"at", "code", "message", "from", "to"} and found["message"]


def test_dates_that_come_from_each_other_are_named():
    content = example()
    content["items"][1]["due"] = "{{#3.start}}"
    content["items"][2]["start"] = "{{#2.due}} + 1"
    [problem] = validate(content, "work_item")
    assert (problem.at, problem.code, problem.params) == ("items.1.due", "dates_in_a_loop", {"items": [2, 3]})
    assert problem.message("en") == "Work items 2 and 3 take their dates from each other."
    assert problem.message("ar") == "عناصر العمل 2 و3 تأخذ تواريخها من بعضها."
    content["items"][2]["start"] = "{{#3.due}}"
    content["items"][2]["due"] = "{{#3.start}} + 1 week"
    assert [problem.code for problem in validate(content, "work_item")] == ["date_from_itself"]


def test_links_join_two_items_of_the_template_once():
    content = example()
    content["links"] += [
        {"from": 2, "to": 3, "type": "FS"},
        {"from": 3, "to": 3, "type": "SS"},
        {"from": 2, "to": 4, "type": "FS"},
        {"from": 1, "to": 2, "type": "blocks", "lag_days": 2.5},
    ]
    assert codes(content) == [
        ("links.1", "link_twice"),
        ("links.2", "link_to_itself"),
        ("links.3", "unknown_item"),
        ("links.4.type", "unreadable"),
        ("links.4.lag_days", "bad_lag"),
    ]


def test_each_kind_has_its_own_cycles_modules_and_project():
    content = example()
    content["cycles"] = [{"n": 1, "name": "Sprint", "start": "TODAY", "end": "TODAY + 2 weeks"}]
    content["modules"] = [{"n": 1, "name": "Setup"}]
    assert codes(content) == [("cycles", "no_cycles_here"), ("modules", "no_modules_here")]
    cycle = example() | {"kind": "cycle", "cycles": [], "modules": []}
    assert codes(cycle, "cycle") == [("cycles", "one_cycle")]
    cycle["cycles"] = [{"n": 1, "name": "Sprint", "start": "{{cycle1.end}} - 2 weeks", "end": "{{first_day}}"}]
    cycle["items"][0]["cycle"] = 1
    assert codes(cycle, "cycle") == []
    cycle["cycles"][0]["end"] = "{{cycle1.start}} + 2 weeks"
    assert codes(cycle, "cycle") == [("cycles.0.end", "cycle_dates_in_a_loop")]


def test_a_project_template_describes_its_project():
    content = example() | {"kind": "project"}
    assert codes(content, "project") == [("project", "needs_project")]
    content["project"] = {
        "name": "Client {{employee}}",
        "kind": "project",
        "lead": {"var": "buddy"},
        "features": {"cycles": True, "modules": True},
        "states": [{"name": "Ready", "group": "unstarted", "color": "#123456", "default": True}],
        "labels": [{"name": "Client"}],
        "views": [{"name": "Late"}],
    }
    content["cycles"] = [{"n": 1, "name": "Sprint 1", "start": "START", "end": "START + 2 weeks"}]
    content["modules"] = [{"n": 1, "name": "Setup", "status": "planned", "lead": {"role": "creator"}}]
    assert codes(content, "project") == []
    content["project"].update(kind="list")
    assert codes(content, "project") == []
    content["project"].update(
        features={"chat": True},
        states=[{"name": "Ready", "group": "unstarted", "default": True}, {"name": "x", "group": "waiting"}],
    )
    content["modules"][0]["status"] = "late"
    assert codes(content, "project") == [
        ("modules.0.status", "unreadable"),
        ("project.features", "unreadable"),
        ("project.states.1.group", "bad_state"),
    ]


def test_limits():
    content = example()
    content["variables"] += [
        {"key": f"v{n}", "type": "text", "name": {"en": f"V{n}"}} for n in range(payload.MOST_VARIABLES)
    ]
    content["items"] += [{"n": n, "title": f"Item {n}"} for n in range(4, payload.MOST_ITEMS + 3)]
    assert codes(content) == [("variables", "too_many_variables"), ("items", "too_many_items")]


def test_a_newer_format_is_refused_and_format_1_is_kept_as_it_is():
    content = example()
    assert upgrade(content) is content
    with pytest.raises(NewerFormat):
        upgrade(copy.deepcopy(content) | {"format": 2})


def test_every_problem_has_a_text_in_both_languages():
    used = set(re.findall(r'problem\([^,()]+, "([a-z_]+)"', Path(payload.__file__).read_text()))
    assert len(used) > 40
    for locale in ("en", "ar"):
        texts = catalogue(locale, "templates")
        assert {code for code in used if f"problem.{code}" not in texts} == set()


@pytest.mark.parametrize("team", [True, {}, {"name": "  "}, {"name": 4}, {"name": "X" * 256}])
def test_team_in_a_plan_needs_a_name(team):
    content = example()
    content["items"][0]["team"] = team
    assert any(p.at == "items.0.team" and p.code == "unreadable" for p in validate(content, "work_item"))
