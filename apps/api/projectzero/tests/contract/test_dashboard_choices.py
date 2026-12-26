# SPDX-License-Identifier: AGPL-3.0-only

"""The period, projects and people chosen above a dashboard, its timeline and workload, pins and the ready-made ones.
Everything is counted through the eyes of the reader, whatever is asked for."""

import json
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from projectzero.core import calendar
from projectzero.core.models import OrgSettings
from projectzero.ins import ready_made, spec
from projectzero.ins.dashboard_models import Dashboard, Pin
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.contract.test_card_data import org  # noqa: F401
from projectzero.tests.desk import refusal
from projectzero.tests.give import give, take
from plane.db.models import Issue, IssueAssignee, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "security")]

# A Wednesday. The week of the organization starts on Sunday, and Friday and Saturday are free.
NOW = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)
TODAY = NOW.date()
COUNT = [{"fn": "count"}]


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    settings = OrgSettings.get()
    settings.timezone, settings.week_starts = "UTC", 6
    settings.save()
    monkeypatch.setattr("django.utils.timezone.now", lambda: NOW)


@pytest.fixture
def ask(org):  # noqa: F811
    def ask(name, kind, query="", **body):
        body = {"source": "work_items", **({} if kind == "timeline" else {"measures": COUNT}), **body}
        answer = org.call[name]("POST", f"dashboards/preview/{query}", {"kind": kind, "spec": body})
        assert answer.status_code == 200, answer.content
        assert answer.json()["error"] is None, answer.json()
        return answer.json()

    return ask


def _made(project, state, name, created=TODAY, **more):
    people = more.pop("people", ())
    item = Issue.objects.create(project=project, state=state, name=name, **more)
    for person in people:
        IssueAssignee.objects.create(issue=item, assignee=person, project=project, workspace_id=project.workspace_id)
    at = datetime.combine(created, datetime.min.time(), UTC) + timedelta(hours=8)
    Issue.objects.filter(pk=item.pk).update(created_at=at)
    return item


@pytest.fixture
def tasks(org):  # noqa: F811
    """Omar's work in A, and as much in B, where Omar is no member."""
    Issue.objects.all().delete()
    for project, state in ((org.proj_a, org.state_a), (org.proj_b, org.state_b)):
        for name, days in (("Today", 0), ("Monday", 2), ("Last week", 9), ("Last month", 30)):
            _made(project, state, name, TODAY - timedelta(days=days), people=[org.omar])
    return org


def test_a_number_follows_the_period_and_is_compared_with_the_one_before(tasks, ask):
    found = ask("Omar", "number", "?period=this_week&compare=1")
    assert found["total"]["count"] == 2
    assert found["period"] == {"date_key": "created_at", "from": "2026-12-13", "to": "2026-12-19"}
    before = found["comparison"]
    # Three days of this week have passed, so that is as much as the last one shows.
    assert before["previous"] == {"from": "2026-12-06", "to": "2026-12-09", "total": before["previous"]["total"]}
    assert before["previous"]["total"]["values"] == [1]
    assert before["changes"] == [{"absolute": "1", "relative": "1.00000000"}]
    line = found["trend"]
    assert [step["value"] for step in line] == [0, 0, 0, 1, 0, 0, 1, 2]
    assert (line[-1]["from"], line[-1]["to"]) == ("2026-12-13", "2026-12-19")
    # The other project counts as much, and nothing of it is in any of these numbers.
    assert ask("Huda", "number", "?period=this_week&compare=1")["total"]["count"] == 4
    nothing = ask("Dana", "number", "?period=this_week&compare=1")
    assert (
        {step["value"] for step in nothing["trend"]} == {nothing["comparison"]["previous"]["total"]["values"][0]} == {0}
    )


def test_a_line_has_no_gaps_and_carries_the_period_before(tasks, ask):
    group = {"key": "created_at", "bucket": "day"}
    found = ask("Omar", "line", "?period=this_week&compare=1", group_by=group)
    assert [row["values"] for row in found["groups"]][:4] == [[0], [1], [0], [1]]
    assert [row["key"] for row in found["groups"]][0] == "2026-12-13"
    assert [row["previous"] for row in found["groups"]][:4] == [[0], [1], [0], [0]]
    assert not any(row["values"][0] for row in ask("Dana", "line", "?period=this_week", group_by=group)["groups"])


def test_the_tasks_behind_a_number_are_those_of_its_period(tasks):
    call = tasks.call["Omar"]
    board = call("POST", "dashboards/", {"name": {"en": "Mine"}}).json()
    place = {"title": "New", "kind": "number", "layout": {"x": 0, "y": 0, "w": 3, "h": 1}}
    card = call(
        "POST", f"dashboards/{board['id']}/cards/", place | {"spec": {"source": "work_items", "measures": COUNT}}
    )
    address = f"dashboards/{board['id']}/cards/{card.json()['id']}/"

    def names(key, query="?period=this_week&compare=1"):
        page = call("POST", f"{address}items/{query}", {"group": {"key": key} if key else None}).json()
        return sorted(row["name"] for row in page["results"])

    assert names(None) == names("current") == ["Monday", "Today"]
    assert names("previous") == ["Last week"]
    assert names(None, "") == ["Last month", "Last week", "Monday", "Today"]
    for query, count in (("", 4), ("?period=this_week", 2), ("?period=this_month", 3), ("?period=this_week", 2)):
        assert call("POST", f"{address}data/{query}", {}).json()["total"]["count"] == count
    assert "2" in call("GET", f"{address}data.csv?period=this_week").content.decode("utf-8-sig").splitlines()[-1]
    assert refusal(call("POST", f"{address}data/?period=soon", {})) == (422, "invalid")


def test_a_hidden_project_or_person_answers_like_one_that_does_not_exist(tasks, ask):
    for query, count in (
        (f"?project={tasks.proj_a.id}", 4),
        (f"?project={tasks.proj_a.id},{tasks.proj_b.id}", 4),
        (f"?person={tasks.omar.id}", 4),
        ("?person=@me", 4),
        (f"?person={tasks.only_b.id}", 0),
    ):
        assert ask("Omar", "number", query)["total"]["count"] == count, query
    for name, hidden in (("project", tasks.proj_b.id), ("person", tasks.only_b.id)):
        for kind in ("number", "timeline", "workload"):
            real, invented = (ask("Omar", kind, f"?{name}={value}") for value in (hidden, uuid.uuid4()))
            assert real | {"computed_at": 0} == invented | {"computed_at": 0}, (name, kind)


def test_a_timeline_shows_only_what_the_reader_can_open(tasks, ask):
    done = State.objects.create(project=tasks.proj_a, name="Done", group="completed", color="#46A758")
    Issue.objects.filter(name="Today").update(start_date=date(2026, 12, 14), target_date=date(2026, 12, 25))
    Issue.objects.filter(name="Monday").update(target_date=date(2026, 12, 10))
    Issue.objects.filter(name="Last week", project=tasks.proj_a).update(target_date=date(2026, 12, 12), state=done)
    Issue.objects.filter(project=tasks.proj_b, name="Last week").update(target_date=date(2027, 3, 1))

    found = ask("Omar", "timeline")
    assert (found["from"], found["today"], found["to"]) == ("2026-11-29", "2026-12-16", "2027-02-20")
    [bar] = found["bars"]
    assert (bar["label"], bar["start"], bar["end"]) == ("Project A", "2026-12-10", "2026-12-25")
    assert (bar["total"], bar["done"], bar["late"]) == (4, 1, 1)
    assert found["more"] is False and found["undated"] == 0
    assert [bar["label"] for bar in ask("Huda", "timeline")["bars"]] == ["Project A", "Project B"]
    assert ask("Dana", "timeline")["bars"] == [] and ask("Dana", "timeline")["undated"] == 0

    found = ask("Omar", "timeline", show="tasks")
    assert [(bar["label"], bar["late"], bar["done"]) for bar in found["bars"]] == [
        ("Monday", 1, 0),
        ("Last week", 0, 1),
        ("Today", 0, 0),
    ]
    assert found["undated"] == 1 and {bar["place"] for bar in found["bars"]} == {"Project A"}
    # A chosen period is the part of time that is shown.
    found = ask("Omar", "timeline", "?period=2026-12-20..2026-12-31", show="tasks")
    assert (found["from"], found["to"], [bar["label"] for bar in found["bars"]]) == (
        "2026-12-20",
        "2026-12-31",
        ["Today"],
    )


def test_workload_counts_the_tasks_a_reader_can_open_against_the_working_days(tasks, ask):
    Issue.objects.filter(name__in=("Today", "Monday")).update(target_date=date(2026, 12, 17))
    Issue.objects.filter(name="Last week").update(target_date=date(2026, 12, 1))
    late = Issue.objects.filter(name="Last month", project=tasks.proj_a)
    late.update(target_date=date(2026, 12, 22))
    IssueAssignee.objects.filter(issue__in=late).delete()

    def rows(name, **more):
        found = ask(name, "workload", weeks=2, per_day=1, **more)
        return found, {
            row["label"]: [(c["value"], c["limit"], c["over"]) for c in row["cells"]] for row in found["people"]
        }

    days = str(sum(calendar.working_week().is_working_day(date(2026, 12, day)) for day in range(13, 20)))
    found, people = rows("Omar")
    assert [week["from"] for week in found["weeks"]] == ["2026-12-13", "2026-12-20"]
    # What is late is still to do, so it is in the current week. What nobody has comes last and has no limit.
    assert list(people.items()) == [
        ("Omar", [("3", days, False), ("0", days, False)]),
        ("No assignee", [("0", None, False), ("1", None, False)]),
    ]
    assert rows("Huda")[1]["Omar"][0] == ("6", days, True)
    assert rows("Dana")[1] == {}


def test_the_tasks_behind_a_week_of_a_person(tasks):
    Issue.objects.filter(name="Today").update(target_date=date(2026, 12, 17))
    Issue.objects.filter(name="Last week").update(target_date=date(2026, 12, 1))
    call = tasks.call["Omar"]
    board = call("POST", "dashboards/", {"name": {"en": "Team"}}).json()
    card = {"title": "", "kind": "workload", "layout": {"x": 0, "y": 0, "w": 12, "h": 3}}
    card = call(
        "POST", f"dashboards/{board['id']}/cards/", card | {"spec": {"source": "work_items", "measures": COUNT}}
    ).json()
    address = f"dashboards/{board['id']}/cards/{card['id']}/"
    for key, expected in (
        (f"{tasks.omar.id}|2026-12-13", {"Today", "Last week"}),
        (f"{tasks.omar.id}|2026-12-20", set()),
        (f"{tasks.only_b.id}|2026-12-13", set()),
        ("None|2026-12-13", set()),
        ("nonsense", set()),
        ("nonsense|2026-12-13", set()),
    ):
        page = call("POST", f"{address}items/", {"group": {"key": key}}).json()
        assert {row["name"] for row in page["results"]} == expected, key
        assert {row["project_id"] for row in page["results"]} <= {str(tasks.proj_a.id)}
    text = call("GET", f"{address}data.csv").content.decode("utf-8-sig")
    assert "Omar" in text and "2 of" in text


def test_logged_hours_by_week(tasks, ask):
    task = Issue.objects.get(project=tasks.proj_a, name="Today")
    hidden = Issue.objects.get(project=tasks.proj_b, name="Today")
    for issue, minutes in ((task, 90), (hidden, 600)):
        TimeEntry.objects.create(issue=issue, user=tasks.omar, minutes=minutes, entry_date=TODAY)
    body = {"source": "time_entries", "measures": [{"fn": "sum", "key": "logged_hours"}], "weeks": 2}
    found = ask("Sara", "workload", **body)
    assert [week["from"] for week in found["weeks"]] == ["2026-12-06", "2026-12-13"]
    assert found["unit"] == "hours"
    # Only the numbers, because the ID of a person can have any digits in it.
    values = [cell["value"] for row in found["people"] for cell in row["cells"]]
    assert values and all("600" not in value and "10" not in value for value in values)


def test_a_pin_is_the_readers_own(org):  # noqa: F811
    board = org.call["Sara"]("POST", "dashboards/", {"name": {"en": "Board"}}).json()
    pin = f"dashboards/{board['id']}/pin/"
    ready = ready_made.IDS["my-work"]
    assert board["is_pinned"] is False
    for _ in range(2):
        assert org.call["Sara"]("PUT", pin).status_code == 204
    assert refusal(org.call["Omar"]("PUT", pin)) == refusal(org.call["Omar"]("PUT", f"dashboards/{uuid.uuid4()}/pin/"))
    assert org.call["Omar"]("PUT", f"dashboards/{ready}/pin/").status_code == 204
    assert Pin.objects.count() == 2
    [row] = org.call["Sara"]("GET", "dashboards/?tab=mine").json()["results"]
    assert row["is_pinned"] is True
    rows = {name: org.call[name]("GET", "dashboards/?tab=ready_made").json()["results"] for name in ("Sara", "Omar")}
    pinned = {name: [row["ready_made"] for row in found if row["is_pinned"]] for name, found in rows.items()}
    assert pinned == {"Sara": [], "Omar": ["my-work"]}
    assert org.call["Sara"]("DELETE", pin).status_code == 204
    assert org.call["Sara"]("GET", f"dashboards/{board['id']}/").json()["is_pinned"] is False


def test_the_list_draws_each_dashboard_without_its_filters_or_numbers(tasks):
    call = tasks.call["Sara"]
    call("GET", "dashboards/?tab=ready_made")
    copy = call("POST", f"dashboards/{ready_made.IDS['deadlines']}/copy/", {"name": {"en": "Mine"}})
    assert copy.status_code == 201 and copy.json()["name"]["label"] == "Mine"
    [row] = call("GET", "dashboards/?tab=mine").json()["results"]
    assert row["description"] and row["ready_made"] is None and "question" not in row
    assert row["card_count"] == len(row["drawing"]) == 8
    assert {key for card in row["drawing"] for key in card} == {"kind", "display", "group", "title", "layout"}
    assert "filters" not in json.dumps(row) and "cards" not in row


def test_every_ready_made_dashboard_fits_one_screen_and_can_be_counted(tasks):
    call = tasks.call["Sara"]
    rows = call("GET", "dashboards/?tab=ready_made").json()["results"]
    assert len(rows) >= 9
    assert [row["ready_made"] for row in rows] == sorted(
        ready_made.TEMPLATES, key=lambda key: ready_made.TEMPLATES[key]["order"]
    )
    for row in rows:
        assert row["question"] and row["group"] and row["description"]
        page = call("GET", f"dashboards/{row['id']}/").json()
        assert max(card["layout"]["y"] + card["layout"]["h"] for card in page["cards"]) <= 7
        for card in page["cards"]:
            assert spec.check(card["kind"], card["spec"]) == card["spec"]
            assert card["kind"] != "progress" or card["spec"].get("target") or card["spec"]["combine"] == "divide"
            address = f"dashboards/{row['id']}/cards/{card['id']}/data/"
            for query in ("", "?period=this_month&compare=1&person=@me"):
                found = call("POST", address + query, {}).json()
                assert found["error"] is None, (row["ready_made"], card["title"], query, found["error"])


def test_a_dashboard_about_money_is_there_only_for_who_may_read_money(org):  # noqa: F811
    call, budget = org.call["Omar"], ready_made.IDS["budget"]
    unknown = refusal(call("GET", f"dashboards/{uuid.uuid4()}/"))

    def keys():
        return {row["ready_made"] for row in call("GET", "dashboards/?tab=ready_made").json()["results"]}

    assert "budget" not in keys()
    for method, address in (("GET", ""), ("POST", "copy/"), ("PUT", "pin/"), ("GET", "pdf/")):
        assert refusal(call(method, f"dashboards/{budget}/{address}")) == unknown, address
    assert not Dashboard.objects.filter(owner=org.omar).exists()
    grant = give(org.omar, ["project.money.read"], {"project": org.proj_a.id})
    assert "budget" in keys()
    copy = call("POST", f"dashboards/{budget}/copy/", {})
    assert copy.status_code == 201 and copy.json()["ready_made"] is None
    take(grant)
    assert "budget" not in keys()


def test_ready_made_dashboards_change_with_their_file_and_the_currency(org, monkeypatch):  # noqa: F811
    ready_made.ensure()
    board = Dashboard.objects.get(ready_made_key="budget")
    ids = set(board.cards.values_list("id", flat=True))
    settings = OrgSettings.get()
    settings.currency = "JPY"
    settings.save()
    ready_made.ensure()
    money = [card for card in board.cards.all() if card.spec["source"] == "project_budgets"]
    assert {card.spec["currency"] for card in money} == {"JPY"}
    assert set(board.cards.values_list("id", flat=True)) == ids

    definition = ready_made.TEMPLATES["deadlines"]
    monkeypatch.setitem(ready_made.TEMPLATES, "deadlines", definition | {"cards": definition["cards"][:2]})
    ready_made.ensure()
    assert Dashboard.objects.get(ready_made_key="deadlines").cards.count() == 2


def test_a_line_with_little_behind_it_starts_earlier_with_zeros(tasks, ask):
    groups = ask("Omar", "line", group_by={"key": "created_at", "bucket": "month"})["groups"]
    assert [row["values"] for row in groups] == [[0], [0], [0], [0], [0], [0], [1], [3]]
    assert (groups[0]["key"], groups[-1]["key"]) == ("2026-05-01", "2026-12-01")


def test_what_has_no_group_is_named_for_what_is_missing(tasks, ask):
    _made(tasks.proj_a, tasks.state_a, "Nobody has it")
    groups = ask("Omar", "bar", group_by={"key": "assignees__id"})["groups"]
    assert {row["label"] for row in groups if row["key"] is None} == {"No assignee"}
