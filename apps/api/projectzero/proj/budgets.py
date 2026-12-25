# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Project spending. Settings, dashboard measures and exports start with the same money scope."""

from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Case, Count, Exists, F, OuterRef, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce, Round
from django.utils import timezone

from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT, PROJECT_MONEY_MANAGE, PROJECT_MONEY_READ, PROJECT_READ
from projectzero.items import money
from projectzero.org import access
from projectzero.proj.budget_models import Budget, Expense, Rate
from projectzero.proj.time_models import TimeEntry
from plane.db.models import User


def _projects(viewer_id):
    projects, _ = access.readable(viewer_id)
    allowed = [place[PROJECT] for place in access.places_with(viewer_id, PROJECT_MONEY_READ)]
    return projects.filter(id__in=allowed, archived_at=None)


def _today():
    return timezone.localdate(timezone=ZoneInfo(OrgSettings.get().timezone or "UTC"))


def _totals(rows, viewer_id):
    """Aggregate separately so that every expense and every minute is counted once.

    Use the same item scope as time reports. Multiply minutes before dividing by 60 and round once per
    project. A missing rate leaves the entry out of the known amount, with a count for the reader.
    """
    expenses = Expense.objects.filter(project_id=OuterRef("project_id"))
    rates = Rate.objects.filter(project_id=OuterRef("project_id"))
    # Writers lock the currency. If imported data breaks that invariant, suppress the inconsistent total.
    rows = rows.exclude(Exists(expenses.exclude(currency=OuterRef("currency")))).exclude(
        Exists(rates.exclude(currency=OuterRef("currency")))
    )
    spent = expenses.order_by().values("project_id").annotate(total=Sum("amount"))
    items = access.scoped.work_items(viewer_id).queryset
    entries = (
        TimeEntry.finished()
        .filter(issue__project_id=OuterRef("project_id"), issue_id__in=items.values("pk"))
        .order_by()
    )
    hourly = Rate.objects.filter(
        project_id=OuterRef("issue__project_id"), user_id=OuterRef("user_id"), starts_on__lte=OuterRef("entry_date")
    ).order_by("-starts_on")
    cost = entries.values("issue__project_id").annotate(total=Sum(F("minutes") * Subquery(hourly.values("amount")[:1])))
    missing = entries.filter(~Exists(hourly)).values("issue__project_id").annotate(total=Count("id"))
    places = Case(When(currency__in=money._WITHOUT, then=0), When(currency__in=money._THREE, then=3), default=2)
    return rows.annotate(
        expense_total=Coalesce(Subquery(spent.values("total")), Decimal(0)),
        labor_total=Round(Coalesce(Subquery(cost.values("total")), Decimal(0)) / Value(Decimal(60)), places),
        unpriced_entries=Coalesce(Subquery(missing.values("total")), 0),
    )


def visible_budgets(viewer_id):
    """One row per budget, limited to active projects with both project and money read access."""
    return _totals(Budget.objects.filter(project__in=_projects(viewer_id)), viewer_id)


def _people(project_id):
    ids = access.holders(PROJECT_READ, {PROJECT: project_id})
    return User.objects.filter(id__in=ids, is_active=True).order_by("display_name", "id")


def _manages(viewer_id, project_id):
    return access.can(viewer_id, PROJECT_MONEY_MANAGE, {PROJECT: project_id})


def _conflict(code):
    return Conflict(code, message_key=f"budgets.{code}")


def read(viewer_id, project_id):
    budget = visible_budgets(viewer_id).filter(project_id=project_id).first()
    if not budget:
        if not _projects(viewer_id).filter(id=project_id).exists():
            raise NotFound()
        if Budget.objects.filter(project_id=project_id).exists():
            raise _conflict("currency_mismatch")
    manage = _manages(viewer_id, project_id)
    currency = budget.currency if budget else OrgSettings.get().currency

    spent = budget.expense_total + budget.labor_total if budget else Decimal(0)

    def amount(value):
        return f"{value:.{money.decimals(currency)}f}"

    expenses = Expense.objects.filter(project_id=project_id, currency=currency).order_by("-spent_on", "-created_at")
    rates = (
        Rate.objects.filter(project_id=project_id, currency=currency)
        .select_related("user")
        .order_by("-starts_on", "-created_at")
    )
    return {
        "can_manage": manage,
        "amount": amount(budget.amount) if budget else None,
        "currency": currency,
        "spent": amount(spent),
        "remaining": amount(budget.amount - spent) if budget else None,
        "today": _today(),
        "expense_total": amount(budget.expense_total if budget else 0),
        "labor_total": amount(budget.labor_total if budget else 0),
        "unpriced_entries": budget.unpriced_entries if budget else 0,
        "people": list(_people(project_id).values("id", "display_name")) if manage else [],
        "expenses": [
            {"id": row.id, "amount": amount(row.amount), "spent_on": row.spent_on, "note": row.note} for row in expenses
        ],
        "rates": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "display_name": row.user.display_name,
                "amount": amount(row.amount),
                "starts_on": row.starts_on,
            }
            for row in rates
        ],
    }


def _new_rate(project_id, data, row_id):
    today = _today()
    start, user_id = data["starts_on"], data["user_id"]
    rows = Rate.objects.filter(project_id=project_id, user_id=user_id)
    if row_id and not rows.filter(pk=row_id, starts_on=start).exists():
        raise NotFound()
    if not _people(project_id).filter(pk=user_id).exists():
        raise Invalid("unknown_member", message_key="budgets.unknown_member")
    if rows.exists():
        # A first rate may price unpriced work. A later one must never replace a rate used by a finished entry.
        if row_id:
            if start <= today:
                raise _conflict("rate_history")
        elif start < today or rows.filter(starts_on__gte=start).exists():
            raise _conflict("rate_history")
        if TimeEntry.finished().filter(issue__project_id=project_id, user_id=user_id, entry_date__gte=start).exists():
            raise _conflict("rate_history")


@transaction.atomic
def save(viewer_id, project_id, serializer, row_id=None):
    """Even before the first budget exists, serialize currency decisions and rate changes on the project."""
    if not _projects(viewer_id).select_for_update(no_key=True).filter(id=project_id).exists():
        raise NotFound()
    if not _manages(viewer_id, project_id):
        raise Refused()
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    budget = Budget.objects.filter(project_id=project_id).first()
    model = serializer.model
    if model is Budget:
        if (
            budget
            and data["currency"] != budget.currency
            and any(kind.objects.filter(project_id=project_id).exists() for kind in (Expense, Rate))
        ):
            raise _conflict("currency_locked")
        # Another amount is another budget to be told about.
        is_new = not budget or (budget.amount, budget.currency) != (data["amount"], data["currency"])
        Budget.objects.update_or_create(project_id=project_id, defaults=data | ({"told_share": 0} if is_new else {}))
    else:
        if not budget:
            raise _conflict("budget_required")
        if budget.currency != data["currency"]:
            raise _conflict("currency_mismatch")
        if model is Expense and data["spent_on"] > _today():
            raise Invalid("future_expense", message_key="budgets.future_expense")
        if model is Rate:
            _new_rate(project_id, data, row_id)
        if row_id:
            if not model.objects.filter(project_id=project_id, pk=row_id).update(**data, updated_at=timezone.now()):
                raise NotFound()
        else:
            model.objects.create(project_id=project_id, **data)
    return read(viewer_id, project_id)
