# SPDX-License-Identifier: AGPL-3.0-only

"""A department's home page: its "About", its quick links and its pinned Pages. Written only by
`projectzero.org.department_home`."""

from django.db import models
from django.db.models import Q

from projectzero.org.models.base import OrgModel
from projectzero.org.models.department import Department

ABOUT_LENGTH = 1000
MOST_LINKS = 12
MOST_PINS = 12


class DepartmentHome(OrgModel):
    """One row per department, made when its page is first saved."""

    id = None
    department = models.OneToOneField(Department, primary_key=True, on_delete=models.CASCADE, related_name="+")
    about_en = models.CharField(max_length=ABOUT_LENGTH, blank=True, default="")
    about_ar = models.CharField(max_length=ABOUT_LENGTH, blank=True, default="")
    updated_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "pz_org_department_home"


class DepartmentLink(OrgModel):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="+")
    title_en = models.CharField(max_length=80, blank=True, default="")
    title_ar = models.CharField(max_length=80, blank=True, default="")
    # `https` only, checked where it is written.
    url = models.CharField(max_length=500)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "pz_org_department_link"
        ordering = ["sort_order", "created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(title_en="", title_ar=""), name="pz_org_department_link_has_a_title"),
            models.CheckConstraint(condition=Q(url__startswith="https://"), name="pz_org_department_link_https"),
        ]


class DepartmentPin(OrgModel):
    """A Page of a project or list of the department. Who sees it is decided each time it is read."""

    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="+")
    page = models.ForeignKey("db.Page", on_delete=models.CASCADE, related_name="+")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "pz_org_department_pin"
        ordering = ["sort_order", "created_at"]
        constraints = [models.UniqueConstraint(fields=["department", "page"], name="pz_org_department_pin_once")]
