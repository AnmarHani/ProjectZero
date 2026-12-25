# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A project's budget, dated expenses and hourly rates, and what an hour on the requests of a department costs."""

from django.db import models

from projectzero.core.models import PzModel


class Amount(PzModel):
    amount = models.DecimalField(max_digits=17, decimal_places=3)
    currency = models.CharField(max_length=3)

    class Meta:
        abstract = True


class Budget(Amount):
    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="+")
    # The highest share of this amount that its managers were told of, see `budget_notices`.
    told_share = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "pz_proj_budget"
        constraints = [models.CheckConstraint(condition=models.Q(amount__gte=0), name="pz_proj_budget_nonnegative")]


class Expense(Amount):
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    spent_on = models.DateField()
    note = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        db_table = "pz_proj_expense"
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="pz_proj_expense_positive")]


class Rate(Amount):
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    starts_on = models.DateField()

    class Meta:
        db_table = "pz_proj_rate"
        constraints = [
            models.UniqueConstraint(fields=["project", "user", "starts_on"], name="pz_proj_rate_once"),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="pz_proj_rate_nonnegative"),
        ]


class DepartmentRate(Amount):
    """What an hour costs on the requests of a department. There is one, and it counts for all the time on them."""

    department = models.OneToOneField("pz_org.Department", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_proj_department_rate"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="pz_proj_department_rate_nonnegative")
        ]
