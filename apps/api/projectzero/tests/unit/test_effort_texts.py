# SPDX-License-Identifier: AGPL-3.0-only

"""How people write an estimate, and how one spreads over the days."""

from datetime import date, timedelta

import pytest

from projectzero.items import effort
from projectzero.items.formula.calendar import WeekCalendar
from projectzero.proj import workload

pytestmark = [pytest.mark.unit, pytest.mark.feature("workload")]

MONDAY = date(2026, 12, 21)


@pytest.mark.parametrize(
    "text, minutes",
    [
        ("4h", 240),
        ("4", 240),
        ("1.5", 90),
        ("1,5 h", 90),
        ("1d 2h", 600),
        ("1d, 2h", 600),
        ("90 min", 90),
        ("2 Days", 960),
        ("٤ ساعات", 240),
        ("1 يوم و 2 ساعة", 600),
        ("0", 0),
    ],
)
def test_the_ways_to_write_it(text, minutes):
    assert effort.parse(text, 480) == minutes


@pytest.mark.parametrize("text", ["", "soon", "4 weeks", "1 2", "-4h", "=4", "999999h", "4h later"])
def test_what_it_is_not(text):
    assert effort.parse(text, 480) is None


class Weekdays(workload.Clock):
    """Monday to Friday, without the organization's calendar. It lists two weeks."""

    def __init__(self, today):
        self.today, self.week = today, WeekCalendar(range(5))
        self.days = [day for day in (today + timedelta(days=n) for n in range(14)) if self.week.is_working_day(day)]


def on(day):
    return MONDAY + timedelta(days=day)


@pytest.mark.parametrize(
    "start, due, days, each",
    [
        (None, 4, [0, 1, 2, 3, 4], 60),
        (-9, 4, [0, 1, 2, 3, 4], 60),
        (3, 8, [3, 4, 7, 8], 75),
        (None, 0, [0], 300),
        (None, -3, [0], 300),
        (5, 6, [6], 300),
        (9, 2, [2], 300),
    ],
    ids=["from today", "started", "over a weekend", "today", "late", "only days off", "start after due"],
)
def test_it_spreads_over_the_working_days_that_are_left(start, due, days, each):
    found, minutes = workload.spread(None if start is None else on(start), on(due), 300, Weekdays(MONDAY))
    assert ([(day - MONDAY).days for day in found], minutes) == (days, each)


def test_a_day_that_is_not_shown_counts_too():
    """A due date can be thousands of years away."""
    days, minutes = workload.spread(None, on(18), 300, Weekdays(MONDAY))
    assert (len(days), minutes) == (10, 20)
    assert workload.spread(None, date(9999, 12, 31), 300, Weekdays(MONDAY))[1] < 0.001


def test_weeks_begin_on_the_first_day_of_the_week():
    now, later = (workload.Window(on(2), "week", period, 6) for period in (0, 1))
    assert (now.cells[:2], len(now.cells), later.first) == ([on(-1), on(6)], 8, on(55))
    assert [now.cell(on(day)) for day in (-2, -1, 5, 6, 54, 55)] == [None, 0, 0, 1, 7, None]


def test_days_begin_today():
    now, later = (workload.Window(on(2), "day", period, 6) for period in (0, 1))
    assert (now.cells[0], len(now.cells), later.first) == (on(2), 14, on(16))
