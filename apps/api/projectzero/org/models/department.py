# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.org.models.base import NamedModel, OrgModel

CODE = r"^[A-Z0-9]{2,6}$"


class Department(NamedModel):
    # Starts the number of every request, as in IT-142, so it never changes.
    code = models.CharField(max_length=6, unique=True)
    # The project that holds its requests, and its working hours.
    queue_project = models.OneToOneField("db.Project", null=True, on_delete=models.PROTECT, related_name="+")
    calendar_id = models.UUIDField(null=True)

    class Meta(NamedModel.Meta):
        db_table = "pz_org_department"
        constraints = [
            *NamedModel.Meta.constraints,
            models.CheckConstraint(condition=Q(code__regex=CODE), name="pz_org_department_code"),
        ]


class DepartmentMember(OrgModel):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_org_department_member"
        constraints = [models.UniqueConstraint(fields=["department", "user"], name="pz_org_department_member_once")]
