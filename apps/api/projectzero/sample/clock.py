# SPDX-License-Identifier: AGPL-3.0-only

"""The time at which something in the sample happens."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from unittest import mock

from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.ins.history_models import CycleInterval, HistoryStart, StatusInterval


@contextmanager
def at(moment):
    """All of our code and Django ask `timezone.now`. What the triggers of the database write has the real time, so that
    is put right afterwards."""
    began = datetime.now(UTC)
    # An entry of the audit log cannot be put right afterwards, and its field asked for the function long ago.
    written = mock.patch.object(AuditEntry._meta.get_field("at"), "_get_default", lambda: moment)
    with mock.patch.object(timezone, "now", lambda: moment), written:
        yield
    for intervals in (StatusInterval.objects, CycleInterval.objects):
        for name in ("entered_at", "left_at"):
            intervals.filter(**{f"{name}__gte": began}).update(**{name: moment})
    noticed = Job.objects.filter(kind__in=("items.changed", "items.recalculate"), state=Job.State.QUEUED)
    noticed.filter(run_at__gte=began).update(run_at=moment, created_at=moment)


def start_history(moment):
    """Charts over time begin where the history does."""
    HistoryStart.objects.update(started_at=moment)


class Days:
    """Days counted from today. A day off becomes the next working day."""

    def __init__(self, today, zone, workdays):
        self.today, self.zone, self.workdays = today, zone, workdays

    def day(self, offset):
        day = self.today + timedelta(days=offset)
        while day.weekday() not in self.workdays:
            day += timedelta(days=1)
        return day

    def moment(self, offset, hour=9, minute=0):
        day = self.day(offset)
        return datetime(day.year, day.month, day.day, hour, minute, tzinfo=self.zone)

    def between(self, first, last):
        """The working days from one offset to another, both included."""
        start = self.today + timedelta(days=first)
        days = (start + timedelta(days=n) for n in range(last - first + 1))
        return [day for day in days if day.weekday() in self.workdays]
