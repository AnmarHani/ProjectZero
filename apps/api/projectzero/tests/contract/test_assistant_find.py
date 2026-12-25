# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.items import query
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.org import changes, roles
from projectzero.org.models import Team, TeamMember
from projectzero.tests.give import give
from projectzero.tests.office import _empty_line, ask, of, office, told  # noqa: F401
from plane.db.models import Issue, Label

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("ai_tasks", "assistant")]


def _answer(*rows):
    return json.dumps({"join": "and", "conditions": [{"property": k, "op": op, "value": v} for k, op, v in rows]})


@pytest.mark.parametrize(
    "question,rows,tree",
    [
        (
            "What is overdue for my department?",
            [("due date", "is", "overdue"), ("assignee", "is", "my department")],
            {
                "and": [
                    {
                        "and": [
                            {"target_date__relative": "before_today"},
                            {"not": {"state_group__in": "completed,cancelled"}},
                        ]
                    },
                    {"assignee_id__in": "@my_department"},
                ]
            },
        ),
        (
            "Show high priority assigned to me",
            [("priority", "is", "high"), ("assignee", "is", "me")],
            {"and": [{"priority__in": "high"}, {"assignee_id__in": "@me"}]},
        ),
        (
            "ما المهام ذات الأولوية العالية المسندة إليّ؟",
            [("priority", "is", "عالية"), ("assignee", "is", "إليّ")],
            {"and": [{"priority__in": "high"}, {"assignee_id__in": "@me"}]},
        ),
        (
            "Which items were created this month and are not done?",
            [("created", "is", "this month"), ("state group", "is not", "done")],
            {"and": [{"created_at__relative": "this:m"}, {"not": {"state_group__in": "completed"}}]},
        ),
    ],
)
def test_project_filter_is_a_list_query_and_a_matching_link(office, ask, question, rows, tree):
    events = ask(question, project=office.web, model="filter", says=_answer(*rows))
    assert [name for name, _ in events] == ["kind", "filter", "done"]
    [result] = of("filter", events)
    assert set(result) == {"tree", "unread", "open"}
    assert result["tree"] == tree and result["unread"] == []
    assert query.check(tree, office.sara.id, office.web.id) == []
    address = urlsplit(result["open"])
    assert address.path == f"/northwind/projects/{office.web.id}/issues/"
    assert json.loads(parse_qs(address.query)["pz_filter"][0]) == tree


@pytest.mark.parametrize(
    ("question", "field", "option"),
    [
        ("Find Region North", "Region", "North"),
        ("ما مهام المنطقة الشمالية؟", "المنطقة", "الشمالية"),
    ],
)
def test_only_available_field_names_and_the_question_leave_the_app(office, ask, fake_ai, question, field, option):
    project = office.web
    item = Issue.objects.create(name="Secret title", project=project, state=project.states["unstarted"])
    visible = Field.objects.create(
        scope_type="project", project=project, name_en="Region", name_ar="المنطقة", type="dropdown"
    )
    chosen = FieldOption.objects.create(field=visible, name_en="North", name_ar="الشمالية")
    restricted = Field.objects.create(scope_type="project", project=project, name_en="Payroll", type="number")
    FieldRole.objects.create(field=restricted, role=roles.builtin("manager"), can_view=True)
    says = _answer((field, "is", option), ("Payroll", "is", "10"), ("Invented", "is", "anything"))
    events = ask(question + "\nOther pasted notes", project=project, model="filter", says=says)
    [draft] = of("filter", events)
    assert draft["tree"] == {f"customproperty_{visible.id}__in": str(chosen.id)}
    assert draft["unread"] == ["Payroll", "Invented"]
    _, body = told(fake_ai)
    sent = json.loads(body)
    assert sent["question"] == question and field in sent["properties"]
    wire = json.dumps(fake_ai.requests, ensure_ascii=False)
    for private in (
        "Other pasted notes",
        item.name,
        str(item.id),
        f"WEB-{item.sequence_id}",
        "Payroll",
        str(restricted.id),
        office.vera.email,
        office.vera.display_name,
        str(chosen.id),
        str(project.id),
        office.finance.name,
    ):
        assert private not in wire


def test_people_and_labels_resolve_locally(office, ask, fake_ai):
    label = Label.objects.create(project=office.web, name="Design", color="#113355")
    answer = _answer(("assignee", "is", "Lina"), ("label", "is", "Design"))
    events = ask("Show Lina's Design items", project=office.web, model="filter", says=answer)
    [result] = of("filter", events)
    assert result["tree"] == {"and": [{"assignee_id__in": str(office.lina.id)}, {"label_id__in": str(label.id)}]}
    assert office.adam.display_name not in json.dumps(fake_ai.requests)


def test_unknown_and_closed_projects_are_the_same_and_never_reach_the_server(office, ask, fake_ai):
    for project in (office.finance, uuid4()):
        events = ask("Show high priority tasks", project=project, model="filter")
        assert of("error", events)[0]["code"] == "not_a_filter"
    assert not fake_ai.requests


def test_the_filter_has_no_counts_and_does_not_depend_on_a_second_project(office, ask):
    def question():
        return of("filter", ask("Show tasks to do", model="filter"))

    before = question()
    give(office.sara, "editor", {"project": office.finance.id})
    assert (
        before
        == question()
        == [
            {
                "tree": {"and": [{"assignee_id__in": "@me"}, {"state_group__in": "unstarted"}]},
                "open": None,
                "unread": [],
            }
        ]
    )


def test_invalid_filter_returns_an_error_instead_of_results(office, ask):
    answer = _answer(("made up", "is", "unknown"))
    events = ask("What is this?", project=office.web, model="filter", says=answer)
    assert of("error", events)[0]["code"] == "not_a_filter"
    assert not of("filter", events)


def test_next_monday_uses_the_same_local_day_as_the_filter_engine(office, ask, monkeypatch):
    # Saturday in UTC but already Sunday in Riyadh, the start of a new week.
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    monkeypatch.setattr(timezone, "now", lambda: datetime(2027, 1, 2, 22, 30, tzinfo=UTC))
    answer = _answer(("due date", "is", "next Monday"))
    events = ask("What is due next Monday?", project=office.web, model="filter", says=answer)
    [result] = of("filter", events)
    assert result["tree"] == {"target_date__exact": "2027-01-11"}


def test_my_team_includes_only_shared_team_members_assignable_here(office, ask, fake_ai):
    sentence = "What is overdue for my team?"
    answer = _answer(("due date", "is", "overdue"), ("assignee", "is", "my team"))
    missing = ask(sentence, project=office.web, model="filter", says=answer)
    assert of("error", missing)[0]["code"] == "not_a_filter"
    with changes.automatic():
        team = Team.objects.create(name_en="Print")
        for member in (office.sara, office.lina, office.vera):
            TeamMember.objects.create(user=member, team=team)
    events = ask(sentence, project=office.web, model="filter", says=answer)
    [result] = of("filter", events)
    tree = result["tree"]
    assert query.check(tree, office.sara.id, office.web.id) == []
    assert tree["and"][0]["and"][0] == {"target_date__relative": "before_today"}
    ids = tree["and"][1]["assignee_id__in"].split(",")
    assert sorted(ids) == sorted([str(office.sara.id), str(office.lina.id)])
    assert "Print" not in str(fake_ai.requests)
    assert all(person not in str(fake_ai.requests) for person in (*ids, "Vera", "Lina"))
