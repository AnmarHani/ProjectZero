# SPDX-License-Identifier: AGPL-3.0-only

"""Working days, as `WORKDAYS`, `WORKDAY`, `ONWORKDAY` and `WEEKSTART` need them.

The formula language only asks; the organization's working calendar answers (`core.calendar`, built with the
templates, design 11.14). Until then, and in tests, `WeekCalendar` answers from working weekdays and holidays. Its
default is Sunday to Thursday, with the week starting on Sunday (SRS A-24.9).
"""

from datetime import timedelta

# Weekdays as Python numbers them: 0 is Monday, 6 is Sunday.
SUNDAY_TO_THURSDAY = frozenset({6, 0, 1, 2, 3})
SUNDAY = 6
# No answer counts or steps further than this many working days, so one formula cannot keep a worker busy.
MAX_WORKING_DAYS = 100_000


class WeekCalendar:
    def __init__(self, workdays=SUNDAY_TO_THURSDAY, holidays=(), week_starts=SUNDAY):
        self.workdays = frozenset(workdays)
        self.holidays = frozenset(holidays)
        self.week_starts = week_starts

    def is_working_day(self, day):
        return day.weekday() in self.workdays and day not in self.holidays

    def working_days_between(self, start, end):
        """The working days from `start` to `end`, both counted, as NETWORKDAYS does; negative when `end` is earlier."""
        if end < start:
            return -self.working_days_between(end, start)
        weeks, rest = divmod((end - start).days + 1, 7)
        count = weeks * len(self.workdays)
        count += sum((start + timedelta(days=weeks * 7 + n)).weekday() in self.workdays for n in range(rest))
        count -= sum(start <= day <= end and day.weekday() in self.workdays for day in self.holidays)
        return count

    def add_working_days(self, day, n):
        """The working day `n` working days after `day`, or before it when `n` is negative. `n = 0` gives `day`."""
        if not self.workdays or abs(n) > MAX_WORKING_DAYS:
            return None
        step = timedelta(days=1 if n > 0 else -1)
        left = abs(n)
        while left:
            day += step
            if self.is_working_day(day):
                left -= 1
        return day

    def on_working_day(self, day, forward):
        """`day` if it is a working day, otherwise the next one, or the one before when `forward` is false."""
        if not self.workdays:
            return None
        step = timedelta(days=1 if forward else -1)
        for _ in range(len(self.holidays) + 8):
            if self.is_working_day(day):
                return day
            day += step
        return None

    def week_start(self, day):
        return day - timedelta(days=(day.weekday() - self.week_starts) % 7)
