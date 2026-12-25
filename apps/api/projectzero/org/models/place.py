# SPDX-License-Identifier: AGPL-3.0-only

"""Where things are in the tree. It gives nobody access. Written by `projectzero.org.placement`."""

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from projectzero.org.models.base import NamedModel, OrgModel
from projectzero.org.models.department import Department


class Folder(NamedModel):
    """Holds projects and lists at the organization root, or those and request types in a department."""

    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="+")
    # Among the folders, projects, lists and types beside it.
    sort_order = models.PositiveIntegerField(default=0)

    class Meta(NamedModel.Meta):
        db_table = "pz_org_folder"
        constraints = [
            *NamedModel.Meta.constraints,
            models.UniqueConstraint(
                Lower("name_en"), condition=Q(department=None) & ~Q(name_en=""), name="pz_org_root_folder_en_once"
            ),
            models.UniqueConstraint(
                Lower("name_ar"), condition=Q(department=None) & ~Q(name_ar=""), name="pz_org_root_folder_ar_once"
            ),
            models.UniqueConstraint(
                "department", Lower("name_en"), condition=~Q(name_en=""), name="pz_org_folder_name_en_once"
            ),
            models.UniqueConstraint(
                "department", Lower("name_ar"), condition=~Q(name_ar=""), name="pz_org_folder_name_ar_once"
            ),
        ]


class ProjectPlace(OrgModel):
    """A project without a row sits at the organization root. Department queues never have a place."""

    class Kind(models.TextChoices):
        PROJECT = "project"
        # For routine and shared tasks. It is made without cycles and modules.
        LIST = "list"

    id = None
    project = models.OneToOneField("db.Project", primary_key=True, on_delete=models.CASCADE, related_name="+")
    department = models.ForeignKey(Department, null=True, on_delete=models.PROTECT, related_name="+")
    # Of the same department, which `placement.put` sees to.
    folder = models.ForeignKey(Folder, null=True, on_delete=models.SET_NULL, related_name="+")
    kind = models.CharField(max_length=7, choices=Kind.choices, default=Kind.PROJECT)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "pz_org_project_place"
