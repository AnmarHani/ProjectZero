# SPDX-License-Identifier: AGPL-3.0-only

"""What is chosen above a dashboard, before any row is read: the days, the ones to compare with, and who can follow."""

from datetime import UTC, date, datetime, timedelta

import pytest

from projectzero.core.errors import Invalid
from projectzero.ins import lens, spec

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("dashboards")]

# A Wednesday. The week of the organization starts on Sunday.
NOW = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)
COUNT = [{"fn": "count"}]


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr("django.utils.timezone.now", lambda: NOW)
    from projectzero.core.models import OrgSettings

    settings = OrgSettings.get()
    settings.timezone, settings.week_starts = "UTC", 6
    settings.save()


def _narrow(kind="number", choice=None, **body):
    checked = spec.check(kind, {"source": "work_items", "measures": COUNT} | body)
    return lens.narrow(kind, checked, None, [checked["filters"]], choice, NOW)


@pytest.mark.parametrize(
    "period, first, last, before",
    [
        ("this_week", "2026-12-13", "2026-12-19", ("2026-12-06", "2026-12-09")),
        ("this_month", "2026-12-01", "2026-12-31", ("2026-11-01", "2026-11-16")),
        ("this_quarter", "2026-10-01", "2026-12-31", ("2026-07-01", "2026-09-15")),
        ("last_30_days", "2026-11-17", "2026-12-16", ("2026-10-18", "2026-11-16")),
        ("2026-12-01..2026-12-05", "2026-12-01", "2026-12-05", ("2026-11-26", "2026-11-30")),
    ],
)
def test_a_period_is_compared_with_the_same_part_of_the_one_before(period, first, last, before):
    window = _narrow(choice=lens.read({"period": period, "compare": "1"})).window
    assert (window.key, str(window.first), str(window.last)) == ("created_at", first, last)
    assert tuple(map(str, window.before)) == before
    assert len(window.line) == lens.LINE and window.line[-1] == (window.first, window.last)
    assert all(end + timedelta(days=1) == start for (_, end), (start, _) in zip(window.line, window.line[1:]))
    assert _narrow(choice=lens.read({"period": period})).window.before is None


def test_dates_that_people_plan_are_compared_whole():
    choice = lens.read({"period": "this_week", "compare": "1"})
    window = _narrow(choice=choice, period="target_date").window
    assert window.before == (date(2026, 12, 6), date(2026, 12, 12))


def test_a_widget_keeps_its_own_comparison_until_a_period_is_chosen():
    own = {"compare": {"date_key": "completed_at", "days": 7}}
    window = _narrow(choice=lens.NOTHING, **own).window
    assert (window.key, str(window.first), str(window.last)) == ("completed_at", "2026-12-10", "2026-12-16")
    assert tuple(map(str, window.before)) == ("2026-12-03", "2026-12-09")
    window = _narrow(choice=lens.read({"period": "2026-11-01..2026-11-30"}), **own).window
    assert (window.key, str(window.first), str(window.before[0])) == ("completed_at", "2026-11-01", "2026-10-02")


@pytest.mark.parametrize(
    "kind, body, key",
    [
        ("number", {}, "created_at"),
        ("number", {"measures": [{"fn": "avg", "key": "time_to_complete_hours"}]}, "completed_at"),
        ("line", {"group_by": {"key": "completed_at", "bucket": "week"}}, "completed_at"),
        ("bar", {"group_by": {"key": "priority"}}, "created_at"),
        ("number", {"filters": {"priority__in": "high"}}, "created_at"),
        ("number", {"period": "start_date", "filters": {"state_group__in": "started"}}, "start_date"),
        # These say how things are now, or have days of their own.
        ("number", {"filters": {"and": [{"state_group__in": "started"}]}}, None),
        ("number", {"filters": {"target_date__relative": "this:w"}}, None),
        ("number", {"measures": [{"fn": "sum", "key": "overdue_items"}]}, None),
        ("number", {"period": ""}, None),
    ],
)
def test_which_widgets_follow_a_period(kind, body, key):
    found = _narrow(kind, lens.read({"period": "this_month"}), **body)
    assert (found.window and found.window.key) == key
    assert found.skipped == ([] if key else ["period"])


def test_a_chosen_period_takes_the_place_of_the_days_the_widget_shows_by_itself():
    group = {"key": "completed_at", "bucket": "week"}
    own = {"and": [{"state_group__in": "completed"}, {"completed_at__relative": "past:3:m"}]}
    found = _narrow("line", lens.read({"period": "this_quarter"}), group_by=group, filters=own)
    assert found.trees == [{"and": [{"state_group__in": "completed"}]}]
    assert _narrow("line", lens.NOTHING, group_by=group, filters=own).trees == [own]


def test_widgets_that_have_no_project_or_person_say_so():
    choice = lens.read({"project": "7f000000-0000-4000-8000-000000000001", "person": "@me"})
    approvals = spec.check("number", {"source": "approval_steps", "measures": COUNT})
    found = lens.narrow("number", approvals, None, [{}], choice, NOW)
    assert (found.trees, found.window, found.skipped) == ([{}], None, ["project", "person"])


@pytest.mark.parametrize(
    "params, name",
    [
        ({"period": "next_year"}, "period"),
        ({"period": "2026-12-05..2026-12-01"}, "period"),
        ({"period": "2026-12-01"}, "period"),
        ({"period": "0001-01-01..0001-01-02"}, "period"),
        ({"period": "9999-01-01..9999-12-31"}, "period"),
        ({"period": "1990-01-01..2026-01-01"}, "period"),
        ({"compare": "yes"}, "compare"),
        ({"project": "everything"}, "project"),
        ({"person": "@everyone"}, "person"),
        ({"project": ",".join(["7f000000-0000-4000-8000-000000000001"] * 51)}, "project"),
    ],
)
def test_what_cannot_be_read_is_refused(params, name):
    with pytest.raises(Invalid) as refused:
        lens.read(params)
    assert refused.value.details == {"fields": {name: "invalid"}}


def test_nothing_chosen_changes_nothing():
    assert lens.read({}) == lens.NOTHING
    # A comparison needs a period to compare.
    assert lens.read({"compare": "1"}) == lens.NOTHING
