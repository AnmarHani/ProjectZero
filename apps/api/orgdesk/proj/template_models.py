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
