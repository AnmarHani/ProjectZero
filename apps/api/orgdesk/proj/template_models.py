# SPDX-License-Identifier: AGPL-3.0-only

"""Templates for work items, cycles and projects (FR-24, design 11.14). A template is read and written whole, so its
content is one JSON document per version; runs, schedules and the trace of what was made come with their own work."""

from django.db import models
from django.db.models import Q
from django.utils import timezone

from orgdesk.core.models import OdModel
from orgdesk.items.field_models import Named


class Template(Named):
    class Kind(models.TextChoices):
        WORK_ITEM = "work_item"
        CYCLE = "cycle"
        PROJECT = "project"

    kind = models.CharField(max_length=9, choices=Kind.choices)
    description_en = models.TextField(blank=True, default="")
    description_ar = models.TextField(blank=True, default="")
    # Plane's icon-or-emoji value, as its pickers write it.
    logo_props = models.JSONField(default=dict)
    # Empty for an example, and for a template whose owner's account is gone.
    owner = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    # Empty: shared with nobody by audience. Places are in `TemplatePlace`.
    audience = models.ForeignKey("od_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    current_version = models.ForeignKey(
        "od_proj.TemplateVersion", null=True, on_delete=models.SET_NULL, related_name="+"
    )
    # What its authors are working on: a payload, or empty when nothing differs from the current version.
    draft = models.JSONField(null=True)
    # Grows with every saved draft, so that an editor that saves late can tell.
    draft_rev = models.PositiveIntegerField(default=0)
    # What it was saved from, if anything. The project is never returned: it is only for telling its managers.
    source_kind = models.CharField(max_length=9, choices=Kind.choices, null=True)
    source_project_id = models.UUIDField(null=True)
    told_managers_at = models.DateTimeField(null=True)
    # Such as "onboarding:en" for the examples that come with OrgDesk.
    example_key = models.CharField(max_length=64, null=True, unique=True)
    hidden_at = models.DateTimeField(null=True)
    # Made by "Repeat" on a work item, and listed under "Repeating" only.
    for_schedule = models.BooleanField(default=False)
    uses = models.PositiveIntegerField(default=0)
    last_used_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_proj_template"
        indexes = [
            models.Index(fields=["owner"], name="od_proj_template_owner"),
            models.Index(fields=["kind"], name="od_proj_template_kind"),
        ]
        constraints = [models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="od_proj_template_has_a_name")]


class TemplatePlace(OdModel):
    """A place a template is shared with. It is offered in every project and list inside it (FR-37.8)."""

    class PlaceType(models.TextChoices):
        ORGANIZATION = "organization"
        DEPARTMENT = "department"
        FOLDER = "folder"
        PROJECT = "project"

    template = models.ForeignKey(Template, on_delete=models.CASCADE, related_name="places")
    place_type = models.CharField(max_length=12, choices=PlaceType.choices)
    department = models.ForeignKey("od_org.Department", null=True, on_delete=models.CASCADE, related_name="+")
    folder = models.ForeignKey("od_org.Folder", null=True, on_delete=models.CASCADE, related_name="+")
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "od_proj_template_place"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(place_type="organization", department=None, folder=None, project=None)
                    | Q(place_type="department", department__isnull=False, folder=None, project=None)
                    | Q(place_type="folder", department=None, folder__isnull=False, project=None)
                    | Q(place_type="project", department=None, folder=None, project__isnull=False)
                ),
                name="od_proj_template_place_one_place",
            ),
            models.UniqueConstraint(
                "template", condition=Q(place_type="organization"), name="od_proj_template_place_organization_once"
            ),
            models.UniqueConstraint("template", "department", name="od_proj_template_place_department_once"),
            models.UniqueConstraint("template", "folder", name="od_proj_template_place_folder_once"),
            models.UniqueConstraint("template", "project", name="od_proj_template_place_project_once"),
        ]


class TemplateVersion(OdModel):
    """A published payload. No code path changes a row: a new version is a new row."""

    template = models.ForeignKey(Template, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    format = models.PositiveSmallIntegerField()
    payload = models.JSONField()
    # {items, variables, cycles, modules}
    counts = models.JSONField(default=dict)
    published_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    published_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "od_proj_template_version"
        constraints = [models.UniqueConstraint("template", "number", name="od_proj_template_version_number_once")]


class TemplateRun(OdModel):
    """One use of a template: one row in the window that uses it, or the many rows of the table for many. It keeps a
    copy of the version's payload until it ends, so a template deleted or changed meanwhile changes nothing."""

    class State(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        PARTLY = "partly"
        FAILED = "failed"
        UNDONE = "undone"

    template = models.ForeignKey(Template, null=True, on_delete=models.SET_NULL, related_name="runs")
    version = models.ForeignKey(TemplateVersion, null=True, on_delete=models.SET_NULL, related_name="+")
    # Copies, so that a run says what it was made from after the template is gone.
    template_name_en = models.CharField(max_length=255, blank=True, default="")
    template_name_ar = models.CharField(max_length=255, blank=True, default="")
    version_number = models.PositiveIntegerField(null=True)
    kind = models.CharField(max_length=9, choices=Template.Kind.choices)
    created_by = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    # The project or list it makes things in; empty for a Project template.
    project = models.ForeignKey("db.Project", null=True, on_delete=models.SET_NULL, related_name="+")
    # For a Project template: where the new projects go, `{department, folder}`.
    place = models.JSONField(default=dict)
    create_labels = models.BooleanField(default=False)
    schedule_id = models.UUIDField(null=True)
    idempotency_key = models.CharField(max_length=64, null=True)
    state = models.CharField(max_length=7, choices=State.choices, default=State.QUEUED)
    total = models.PositiveIntegerField(default=0)
    done = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)
    # The version's payload, emptied when the run ends.
    payload = models.JSONField(null=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    undo_until = models.DateTimeField(null=True)
    undone_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_proj_template_run"
        constraints = [
            models.UniqueConstraint("created_by", "idempotency_key", name="od_proj_template_run_sent_once"),
        ]
        indexes = [models.Index(fields=["created_by", "created_at"], name="od_proj_template_run_mine")]


class TemplateInstance(OdModel):
    """One row of a run: what one set of answers made. It is made whole or not at all."""

    class State(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"
        UNDONE = "undone"
        # Taking the run back left it, because somebody changed it.
        KEPT = "kept"

    run = models.ForeignKey(TemplateRun, on_delete=models.CASCADE, related_name="instances")
    position = models.PositiveIntegerField()
    start_on = models.DateField()
    # As filled in; emptied 30 days after the run.
    values = models.JSONField(default=dict)
    # For a Project template: the name, code and lead typed for this row.
    project_values = models.JSONField(default=dict)
    state = models.CharField(max_length=7, choices=State.choices, default=State.QUEUED)
    # {code, at, details}
    error = models.JSONField(null=True)
    label = models.CharField(max_length=255, blank=True, default="")
    root_kind = models.CharField(max_length=9, blank=True, default="")
    root_id = models.UUIDField(null=True)
    # The IDs it wrote: {project, cycles, modules, issues, relations, views, labels, grants}.
    made = models.JSONField(default=dict)
    # Plane's history epoch when it was made, to tell later changes from its own.
    sealed_epoch = models.BigIntegerField(null=True)
    # Who changed it, when taking the run back left it.
    kept_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "od_proj_template_instance"
        constraints = [models.UniqueConstraint("run", "position", name="od_proj_template_instance_position_once")]
        ordering = ["position"]


class MadeFrom(OdModel):
    """What a work item, a cycle or a project was made from (FR-24.57). It does not hang on the run, which may be
    deleted."""

    issue = models.OneToOneField("db.Issue", null=True, on_delete=models.CASCADE, related_name="+")
    cycle = models.OneToOneField("db.Cycle", null=True, on_delete=models.CASCADE, related_name="+")
    project = models.OneToOneField("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    template = models.ForeignKey(Template, null=True, on_delete=models.SET_NULL, related_name="+")
    template_name_en = models.CharField(max_length=255, blank=True, default="")
    template_name_ar = models.CharField(max_length=255, blank=True, default="")
    version_number = models.PositiveIntegerField(null=True)
    made_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    made_at = models.DateTimeField(default=timezone.now)
    # The work item at the top of what one row made.
    top = models.BooleanField(default=False)

    class Meta:
        db_table = "od_proj_made_from"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(issue__isnull=False, cycle=None, project=None)
                    | Q(issue=None, cycle__isnull=False, project=None)
                    | Q(issue=None, cycle=None, project__isnull=False)
                ),
                name="od_proj_made_from_one_thing",
            )
        ]


class Schedule(OdModel):
    """A template made again and again in one project (FR-24.59 to FR-24.64). It creates as its owner, with the rights
    the owner has at that moment, and each occurrence at most once."""

    class State(models.TextChoices):
        ON = "on"
        PAUSED = "paused"
        ENDED = "ended"

    template = models.ForeignKey(Template, null=True, on_delete=models.SET_NULL, related_name="schedules")
    # Copies, so that a schedule whose template was deleted still says what it made.
    template_name_en = models.CharField(max_length=255, blank=True, default="")
    template_name_ar = models.CharField(max_length=255, blank=True, default="")
    owner = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    # The rule of `items/repeat.py`, or empty when the next one comes a set number of days after the last is finished.
    repeat = models.JSONField(null=True)
    after_done_days = models.PositiveSmallIntegerField(null=True)
    ahead_days = models.PositiveSmallIntegerField(default=0)
    # For each variable `{"value": …}` or `{"rule": …}`, the rule worked out with START as the occurrence's day.
    values = models.JSONField(default=dict)
    # The start day of the next occurrence, and when it is made: empty while the last one is not finished yet.
    next_start_on = models.DateField(null=True)
    next_run_at = models.DateTimeField(null=True)
    last_start_on = models.DateField(null=True)
    last_root_id = models.UUIDField(null=True)
    state = models.CharField(max_length=6, choices=State.choices, default=State.ON)
    pause_reason = models.CharField(max_length=32, blank=True, default="")
    ends_on = models.DateField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)
    # The work item "Repeat" was chosen on, whose Properties panel shows the schedule (FR-24.62).
    work_item_id = models.UUIDField(null=True)

    class Meta:
        db_table = "od_proj_schedule"
        indexes = [
            models.Index(fields=["state", "next_run_at"], name="od_proj_schedule_due"),
            models.Index(fields=["project"], name="od_proj_schedule_project"),
            models.Index(fields=["work_item_id"], name="od_proj_schedule_work_item"),
        ]
