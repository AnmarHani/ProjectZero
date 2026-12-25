# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.core.models import PzModel
from projectzero.req.models.approval import PartManager
from projectzero.req.models.request import Request


class TaskManager(PartManager):
    def of_task(self, issue_id):
        """For a work item that the caller may open. Which of the requests they may open, `visible_to` says."""
        return self._rows().filter(issue=issue_id)


class Task(PzModel):
    """A work item of a project that a request led to. It goes with either of them."""

    request = models.ForeignKey(Request, on_delete=models.CASCADE, related_name="+", db_index=False)
    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")

    objects = TaskManager()

    class Meta:
        db_table = "pz_req_task"
        constraints = [models.UniqueConstraint(fields=["request", "issue"], name="pz_req_task_once")]
