# SPDX-License-Identifier: AGPL-3.0-only

"""Time logged on work items (FR-25, design 9.5). Plane's edition has only the project switch
`is_time_tracking_enabled`, so the entries and the lock are ours."""

from django.db import models
from django.db.models import Q

from orgdesk.core.models import OdModel


class TimeEntry(OdModel):
    """One stretch of work by one person on one item: a timer, or time added by hand.

    A timer has `started_at`; it runs while `ended_at` is empty, and its minutes are written when it stops. Time added
    by hand has neither. The entry hangs on the item, so it follows the item to another project.
    """

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    started_at = models.DateTimeField(null=True)
    ended_at = models.DateTimeField(null=True)
    minutes = models.PositiveIntegerField(default=0)
    note = models.TextField(blank=True, default="")
    # The day the work started, in the person's time zone.
    entry_date = models.DateField()
    # Stopped by the upkeep after 12 hours: the person is asked for the right time.
    asks_time = models.BooleanField(default=False)

    class Meta:
        db_table = "od_proj_time_entry"
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(started_at__isnull=False, ended_at__isnull=True),
                name="od_proj_time_one_running",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "entry_date"], name="od_proj_time_user_day"),
            models.Index(fields=["issue", "entry_date"], name="od_proj_time_item_day"),
        ]

    @property
    def running(self):
        return self.started_at is not None and self.ended_at is None


class TimeLock(OdModel):
    """Nobody adds, changes or deletes an entry of the project on or before `locked_until` (FR-25.4)."""

    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="+")
    locked_until = models.DateField()
    set_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "od_proj_time_lock"
