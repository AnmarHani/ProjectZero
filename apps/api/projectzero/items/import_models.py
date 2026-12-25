# SPDX-License-Identifier: AGPL-3.0-only

"""Work items brought in from a file. Both tables are the importer's own: nobody else is shown what is in them."""

from django.db import models

from projectzero.core.models import PzModel


class TaskImport(PzModel):
    class State(models.TextChoices):
        # The file is here and nothing is made yet.
        DRAFT = "draft"
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        # Being taken back, and taken back.
        UNDOING = "undoing"
        UNDONE = "undone"

    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    person = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    state = models.CharField(max_length=7, choices=State.choices, default=State.DRAFT)
    # Emptied after a day.
    file = models.ForeignKey("db.FileAsset", null=True, on_delete=models.SET_NULL, related_name="+")
    file_name = models.CharField(max_length=255)
    # How the file is read and what each column is for, see `projectzero.items.imports.plan.Plan`.
    mapping = models.JSONField(default=dict)
    automations = models.BooleanField(default=False)
    # {total, done, failed, left_out, undone, kept}
    counts = models.JSONField(default=dict)
    # The rows that became nothing: [{row, column, code, value}]. Emptied with the file.
    problems = models.JSONField(default=list)
    finished_at = models.DateTimeField(null=True)
    undone_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_items_import"
        indexes = [models.Index(fields=["person", "project", "-created_at"], name="pz_items_import_mine")]


class TaskImportRow(PzModel):
    """One work item that an import made. What it was at that moment tells later whether anybody changed it."""

    task_import = models.ForeignKey(TaskImport, on_delete=models.CASCADE, related_name="rows")
    row = models.PositiveIntegerField()
    # Named for nobody: Plane walks the named relations of a work item when it is deleted.
    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")
    # What `plane_create.seals` made of it.
    seal = models.CharField(max_length=64)
    # The time that the history of its creation has.
    epoch = models.BigIntegerField()
    kept = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_import_row"
        constraints = [models.UniqueConstraint("task_import", "row", name="pz_items_import_row_once")]
