# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Historical observations maintained atomically by core/sql/history.sql."""

from django.contrib.postgres.functions import RandomUUID
from django.db import models
from django.db.models import Q


class HistoryStart(models.Model):
    """The single instant at which the installation snapshot was taken."""

    started_at = models.DateTimeField(primary_key=True)

    class Meta:
        db_table = "pz_ins_history_start"


class ObservedInterval(models.Model):
    id = models.UUIDField(primary_key=True, db_default=RandomUUID())
    # Deleting a parent is handled by the same trigger as bulk updates, without consulting Django's collector.
    issue = models.ForeignKey("db.Issue", on_delete=models.DO_NOTHING, db_constraint=False, related_name="+")
    project_id = models.UUIDField()
    entered_at = models.DateTimeField()
    left_at = models.DateTimeField(null=True)

    class Meta:
        abstract = True


class StatusInterval(ObservedInterval):
    """An observed stay in a state, including its completion classification at the time."""

    state_id = models.UUIDField(null=True)
    completed = models.BooleanField()

    class Meta:
        db_table = "pz_ins_status_interval"
        constraints = [
            models.UniqueConstraint(fields=["issue"], condition=Q(left_at=None), name="pz_ins_one_current_status")
        ]


class CycleInterval(ObservedInterval):
    """A continuous spell of membership, even when the same link row is later reassigned."""

    cycle_id = models.UUIDField(db_index=True)

    class Meta:
        db_table = "pz_ins_cycle_interval"
        constraints = [
            models.UniqueConstraint(
                fields=["issue", "cycle_id"], condition=Q(left_at=None), name="pz_ins_one_membership"
            )
        ]


class CycleDay(models.Model):
    """One item in one cycle at local close of day, or now for the day in progress."""

    id = models.CharField(max_length=48, primary_key=True)
    issue = models.ForeignKey("db.Issue", on_delete=models.DO_NOTHING, db_constraint=False, related_name="+")
    project_id = models.UUIDField()
    cycle_id = models.UUIDField()
    snapshot_day = models.DateField()
    completed = models.BooleanField()

    class Meta:
        managed = False
        db_table = "pz_ins_cycle_day"
