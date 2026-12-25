# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Tells whoever manages a project and may see its money that 80% or all of the budget is spent, once each."""

from decimal import Decimal

from projectzero.core import jobs, notify
from projectzero.core.permissions import PROJECT, PROJECT_MANAGE, PROJECT_MONEY_READ
from projectzero.items import money
from projectzero.org import access
from projectzero.proj.budget_models import Budget
from projectzero.proj.budgets import visible_budgets
from plane.db.models import User

NEAR, SPENT = "project.budget_near", "project.budget_spent"
notify.register_kind(NEAR, about_item=False)
notify.register_kind(SPENT, about_item=False)
JOB = "projects.budget_notices"
# From the highest, so that a budget spent at one go is told of once.
SHARES = ((100, SPENT), (80, NEAR))


def queue():
    jobs.enqueue(JOB, {}, dedupe_key=JOB)


@jobs.handler(JOB)
def tell(_payload=None):
    """Looks at every budget that was not spent the last time. It runs every 15 minutes."""
    waiting = Budget.objects.filter(amount__gt=0, told_share__lt=100, project__archived_at=None)
    for budget_id, project_id, told in waiting.values_list("id", "project_id", "told_share"):
        place = {PROJECT: project_id}
        people = User.objects.filter(
            id__in=access.holders(PROJECT_MANAGE, place) & access.holders(PROJECT_MONEY_READ, place), is_active=True
        ).order_by("id")
        # They all see the same total: each of them may open the whole project.
        budget = people and visible_budgets(people[0].id).filter(id=budget_id).select_related("project").first()
        if not budget:
            continue
        spent = budget.expense_total + budget.labor_total
        share, kind = next(((at, kind) for at, kind in SHARES if spent * 100 >= budget.amount * at), (0, None))
        if share <= told or not Budget.objects.filter(id=budget_id, told_share=told).update(told_share=share):
            continue
        notify.send(
            kind,
            [person.id for person in people],
            place=place,
            title_key=f"budgets.{kind.removeprefix('project.')}_title",
            text_key=f"budgets.{kind.removeprefix('project.')}_text",
            params={
                "project": budget.project.name,
                "spent": amount(spent, budget.currency),
                "budget": amount(budget.amount, budget.currency),
            },
            open={"type": "settings", "page": f"projects/{project_id}"},
        )


def amount(value, currency):
    # Between marks that keep it together in an Arabic sentence.
    return f"\u2068{Decimal(value):,.{money.decimals(currency)}f} {currency}\u2069"
