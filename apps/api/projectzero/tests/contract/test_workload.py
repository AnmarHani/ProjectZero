# SPDX-License-Identifier: AGPL-3.0-only

"""Who has how much to do, who sees it, and moving work to somebody else or to another day."""

import json
import uuid
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from projectzero.core import calendar
from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.items.effort_models import Effort
from projectzero.items.formula.calendar import WeekCalendar
from projectzero.org import capacity, changes
from projectzero.org.models import Team
from projectzero.proj import workload
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import caller, go_on_leave, refusal
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("workload")]

MONDAY = date(2026, 12, 21)
HOUR = 60


def on(day):
    return MONDAY + timedelta(days=day)


@pytest.fixture
def web(workspace, make_user, monkeypatch):
    """Mona manages the website, where Sara and Omar work. Omar also works on something secret of Boss's."""
    monkeypatch.setattr(workload.zones, "today", lambda user=None: MONDAY)
    calendar.update(workspace.owner, week_starts=0, working_days={0, 1, 2, 3, 4}, holidays=[])
    found = SimpleNamespace()
    for name in ("mona", "sara", "omar", "vera", "boss"):
        setattr(found, name, make_user(f"{name}@example.com", display_name=name.title()))
    for name, people in (
        ("website", {"mona": "manager", "sara": "editor", "omar": "editor", "vera": "reader"}),
        ("secret", {"boss": "manager", "omar": "editor"}),
    ):
        project = Project.objects.create(name=name.title(), identifier=name[:3].upper(), workspace=workspace, network=0)
        State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#333")
        State.objects.create(name="Done", project=project, group="completed", color="#333")
        for person, role in people.items():
            give(getattr(found, person), role, {"project": project.id})
        setattr(found, name, project)
    return found


def make(project, *people, hours=None, start=None, due=None, name="Work", **values):
    issue = Issue.objects.create(
        project=project,
        name=name,
        start_date=None if start is None else on(start),
        target_date=None if due is None else on(due),
        **values,
    )
    for person in people:
        IssueAssignee.objects.create(issue=issue, assignee=person, project=project)
    if hours:
        Effort.objects.create(issue=issue, minutes=hours * HOUR)
    return issue


def table(user, **params):
    answer = caller(user)("GET", "workload/?" + "&".join(f"{key}={value}" for key, value in params.items()))
    assert answer.status_code == 200, answer.content
    return answer.json()


def read(user, **params):
    return {row["person"]["display_name"]: row for row in table(user, **params)["people"]}


def hours(row, key="planned", cells=7):
    return [cell[key] / HOUR for cell in row["cells"][:cells]]


class TestTheHours:
    def test_what_is_left_is_spread_over_the_days_and_shared_by_the_assignees(self, web):
        shared = make(web.website, web.sara, web.omar, hours=24, due=3)
        TimeEntry.objects.create(issue=shared, user=web.vera, entry_date=on(-3), minutes=8 * HOUR)
        make(web.website, web.sara, hours=5, due=-2, name="Late")
        rows = read(web.mona)
        assert hours(rows["Sara"]) == [7, 2, 2, 2, 0, 0, 0]
        assert hours(rows["Omar"]) == [2, 2, 2, 2, 0, 0, 0]
        assert hours(rows["Sara"], "available") == [8, 8, 8, 8, 8, 0, 0]

    def test_finished_work_and_more_time_than_estimated_plan_nothing(self, web):
        done = State.objects.get(project=web.website, group="completed")
        make(web.website, web.sara, hours=8, due=1, state=done)
        over = make(web.website, web.sara, hours=2, due=1)
        TimeEntry.objects.create(issue=over, user=web.sara, entry_date=on(-1), minutes=3 * HOUR)
        assert sum(hours(read(web.sara)["Sara"])) == 0

    def test_holidays_and_a_persons_own_hours(self, web):
        calendar.update(
            web.mona, week_starts=0, working_days={0, 1, 2, 3, 4}, holidays=[{"on": on(1), "name": {"en": "Off"}}]
        )
        with changes.change(web.mona) as ch:
            capacity.put(ch, web.sara.id, 20, on(3))
        assert hours(read(web.sara)["Sara"], "available") == [8, 0, 8, 4, 4, 0, 0]

    def test_somebody_away_has_no_hours_and_nobody_reads_why(self, web):
        go_on_leave(web.sara, web.vera, days=(1, 2))
        row = read(web.mona)["Sara"]
        assert hours(row, "available") == [8, 0, 0, 8, 8, 0, 0]
        assert "leave" not in json.dumps(row)

    def test_weeks(self, web):
        make(web.website, web.sara, hours=20, due=11)
        row = read(web.sara, by="week")["Sara"]
        assert [cell["date"] for cell in row["cells"]] == [on(7 * week).isoformat() for week in range(8)]
        assert (hours(row, cells=3), hours(row, "available", 2)) == ([10, 10, 0], [40, 40])

    def test_the_periods_follow_each_other(self, web, monkeypatch):
        make(web.website, web.sara, hours=28, due=20)
        make(web.website, web.sara, hours=15, start=14, due=18)
        calendar.update(
            web.mona, week_starts=0, working_days={0, 1, 2, 3, 4}, holidays=[{"on": on(15), "name": {"en": "Off"}}]
        )
        first, second = (table(web.sara, period=period) for period in (0, 1))
        assert (first["from"], first["to"], second["from"]) == tuple(on(day).isoformat() for day in (0, 13, 14))
        assert hours(first["people"][0]) == [2, 2, 2, 2, 2, 0, 0]
        assert hours(second["people"][0]) == [5.75, 0, 5.75, 5.75, 5.75, 0, 0]
        # On a Wednesday too, the weeks are whole and none comes twice.
        monkeypatch.setattr(workload.zones, "today", lambda user=None: on(2))
        first, second = (table(web.sara, by="week", period=period) for period in (0, 1))
        assert (first["from"], first["to"], second["from"]) == tuple(on(day).isoformat() for day in (0, 55, 56))

    def test_a_due_date_far_away_is_counted_and_not_walked_to(self, web, monkeypatch):
        issue = make(web.website, web.sara, hours=2000, due=0)
        Issue.objects.filter(id=issue.id).update(target_date="9999-12-31")
        asked = []
        for week in (calendar.WorkingWeek, WeekCalendar):
            answer = week.is_working_day
            monkeypatch.setattr(week, "is_working_day", lambda *args, answer=answer: asked.append(1) or answer(*args))
        path = f"workload/people/{web.sara.id}/?from={on(0)}&to={on(0)}"
        [task] = caller(web.sara)("GET", path).json()["tasks"]
        assert (task["id"], task["minutes"]) == (str(issue.id), 0)
        assert len(asked) < 100
        assert hours(read(web.sara)["Sara"], cells=1) == [0]
        assert len(asked) < 100

    def test_it_begins_with_the_day_where_the_organization_is(self, web, monkeypatch):
        monkeypatch.undo()
        OrgSettings.objects.update(timezone="Pacific/Kiritimati")
        # 25 hours behind, so it is never the same day.
        web.sara.user_timezone = "Pacific/Pago_Pago"
        web.sara.save()
        today = workload.zones.today()
        assert workload.zones.today(web.sara) < today
        late = Issue.objects.create(project=web.website, name="Late", target_date=today - timedelta(days=9))
        IssueAssignee.objects.create(issue=late, assignee=web.sara, project=web.website)
        Effort.objects.create(issue=late, minutes=3 * HOUR)
        found = table(web.sara)
        assert found["from"] == found["today"] == found["people"][0]["cells"][0]["date"] == today.isoformat()
        assert hours(found["people"][0], cells=2) == [3, 0]

    def test_what_no_cell_can_show_is_counted(self, web):
        make(web.website, web.sara, hours=4)
        make(web.website, web.sara, due=2)
        make(web.website, web.sara)
        row = read(web.sara)["Sara"]
        assert (row["undated"], row["unestimated"]) == (2, 2)
        for what, names in (("estimate", 2), ("dates", 2)):
            answer = caller(web.sara)("GET", f"workload/without-{what}/").json()
            assert (answer["count"], len(answer["tasks"]), answer["next"]) == (names, names, None)

    @pytest.mark.parametrize("period", ["from=2026-12-21&to=2026-12-28", "from=2026-12-21&to=2026-12-20", "from=x", ""])
    def test_a_period_is_checked(self, web, period):
        path = f"workload/people/{web.sara.id}/?{period}"
        assert refusal(caller(web.sara)("GET", path)) == (422, "invalid_period")
        for wrong in ("by=year", "period=-1", "period=x"):
            assert caller(web.sara)("GET", f"workload/?{wrong}").status_code == 422


class TestWhoSeesWhom:
    def test_managers_see_the_members_and_everybody_else_themselves(self, web):
        assert read(web.mona).keys() == {"Mona", "Sara", "Omar"}
        assert read(web.sara).keys() == {"Sara"}
        assert read(web.vera).keys() == {"Vera"}

    def test_a_lead_sees_the_team(self, web):
        with changes.automatic():
            team = Team.objects.create(name_en="Crew")
            team.members.create(user=web.vera, is_lead=True)
            team.members.create(user=web.boss)
        assert read(web.vera).keys() == {"Vera", "Boss"}
        assert read(web.vera, place=f"team:{team.id}").keys() == {"Vera", "Boss"}
        assert caller(web.vera)("GET", "workload/places/").json()["teams"] == [{"id": str(team.id), "label": "Crew"}]

    def test_hidden_work_is_hours_and_nothing_more(self, web):
        make(web.secret, web.omar, hours=6, due=0, name="The merger")
        make(web.secret, web.omar, name="No dates")
        row = read(web.mona)["Omar"]
        assert (hours(row)[0], hours(row, "other")[0]) == (0, 6)
        assert (row["undated"], row["unestimated"]) == (0, 0)
        path = f"workload/people/{web.omar.id}/?from={on(0)}&to={on(0)}"
        assert caller(web.mona)("GET", path).json() == {"tasks": [], "other": 6 * HOUR}
        assert hours(read(web.omar)["Omar"])[0] == 6
        [task] = caller(web.omar)("GET", path).json()["tasks"]
        assert (task["name"], task["minutes"], task["estimate"], task["can_change"]) == ("The merger", 360, 360, True)

    def test_a_place_that_is_not_there_and_one_that_is_closed_look_the_same(self, web):
        for place in (f"project:{web.secret.id}", f"project:{uuid.uuid4()}", f"team:{uuid.uuid4()}", "x"):
            answer = caller(web.mona)("GET", f"workload/?place={place}")
            assert refusal(answer) == (404, "not_found")
        path = f"workload/people/{web.boss.id}/?from={on(0)}&to={on(0)}"
        assert refusal(caller(web.mona)("GET", path)) == (404, "not_found")

    def test_a_project_lists_its_members_with_all_their_work(self, web):
        make(web.secret, web.omar, hours=6, due=0)
        make(web.website, web.omar, hours=1, due=0)
        row = read(web.mona, place=f"project:{web.website.id}")["Omar"]
        assert (hours(row)[0], hours(row, "other")[0]) == (1, 6)


class TestMoving:
    @pytest.fixture
    def work(self, web):
        return make(web.website, web.sara, hours=8, start=0, due=1)

    def body(self, people, start, due, previous):
        def plan(people, start, due):
            return {
                "assignee_ids": [str(person.id) for person in people],
                "start_date": on(start).isoformat(),
                "target_date": on(due).isoformat(),
            }

        return plan(people, start, due) | {"previous": plan(*previous)}

    def test_to_somebody_else_on_another_day_and_back(self, web, work):
        put = caller(web.mona)
        there = self.body([web.omar], 2, 3, ([web.sara], 0, 1))
        answer = put("PUT", f"workload/items/{work.id}/", there)
        assert answer.status_code == 200, answer.content
        assert answer.json()["assignees"] == [str(web.omar.id)]
        assert hours(read(web.mona)["Omar"]) == [0, 0, 4, 4, 0, 0, 0]
        assert refusal(put("PUT", f"workload/items/{work.id}/", there)) == (409, "stale")
        back = self.body([web.sara], 0, 1, ([web.omar], 2, 3))
        assert put("PUT", f"workload/items/{work.id}/", back).status_code == 200
        assert hours(read(web.mona)["Sara"]) == [4, 4, 0, 0, 0, 0, 0]

    def test_only_by_who_may_write_and_to_who_is_a_member(self, web, work):
        there = self.body([web.boss], 0, 1, ([web.sara], 0, 1))
        path = f"workload/items/{work.id}/"
        assert refusal(caller(web.mona)("PUT", path, there)) == (422, "cannot_be_assigned")
        assert caller(web.vera)("PUT", path, there).status_code == 403
        assert refusal(caller(web.boss)("PUT", path, there)) == (404, "not_found")
        assert caller(web.mona)("PUT", path, self.body([web.sara], 3, 1, ([web.sara], 0, 1))).status_code == 422


class TestHoursAWeek:
    def test_who_manages_people_sets_them(self, web, make_user):
        admin = make_user("admin@example.com")
        give(admin, "admin", ORG)
        path = f"people/{web.sara.id}/hours/"
        for _ in range(2):
            answer = caller(admin)("PUT", path, {"hours_per_week": 20, "starts_on": on(0).isoformat()})
        assert answer.json() == {"rows": [{"starts_on": on(0).isoformat(), "hours_per_week": 20.0}]}
        assert read(web.sara)["Sara"]["hours_per_week"] == 20
        assert AuditEntry.objects.get(action="person.hours_changed").target_id == str(web.sara.id)
        for person in (web.sara, web.mona):
            assert (
                refusal(caller(person)("PUT", path, {"hours_per_week": 10, "starts_on": on(0).isoformat()}))[0] == 404
            )
        for wrong in ({"hours_per_week": 200, "starts_on": on(0).isoformat()}, {"hours_per_week": 10}):
            assert caller(admin)("PUT", path, wrong).status_code == 422
        caller(admin)("PUT", path, {"hours_per_week": None, "starts_on": on(0).isoformat()})
        assert hours(read(web.sara)["Sara"], "available")[0] == 8
