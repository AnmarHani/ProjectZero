# SPDX-License-Identifier: AGPL-3.0-only

"""Time logged on work items. Plane's edition has only the project switch
`is_time_tracking_enabled`, so the entries and the lock are ours."""

from datetime import timedelta

from django.db import models
from django.db.models import Q

from projectzero.core.models import PzModel

OPEN = Q(started_at__isnull=False, ended_at__isnull=True)


class TimeEntry(PzModel):
    """One stretch of work by one person on one item: a timer, or time added by hand.

    An open timer has a start but no end. Pausing leaves it open. Only stopping writes its minutes. Time added
    by hand has neither. The entry hangs on the item, so it follows the item to another project.
    """

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    started_at = models.DateTimeField(null=True)
    ended_at = models.DateTimeField(null=True)
    paused_at = models.DateTimeField(null=True)
    # Completed pauses only. Preserve sub-second precision until the timer stops.
    paused_duration = models.DurationField(default=timedelta)
    minutes = models.PositiveIntegerField(default=0)
    note = models.TextField(blank=True, default="")
    # The day the work started, in the person's time zone.
    entry_date = models.DateField()
    # Stopped by the upkeep after 12 hours: the person is asked for the right time.
    asks_time = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_proj_time_entry"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "issue"],
                condition=OPEN,
                name="pz_proj_time_one_open_per_item",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "entry_date"], name="pz_proj_time_user_day"),
            models.Index(fields=["issue", "entry_date"], name="pz_proj_time_item_day"),
        ]

    @classmethod
    def finished(cls):
        """Manual entries and stopped timers count in both reports and formulas."""
        return cls.objects.exclude(OPEN)

    @property
    def is_open(self):
        return self.started_at is not None and self.ended_at is None

    @property
    def running(self):
        return self.is_open and self.paused_at is None


class TimeLock(PzModel):
    """Nobody adds, changes or deletes an entry of the project on or before `locked_until`."""

    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="+")
    locked_until = models.DateField()
    set_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "pz_proj_time_lock"
