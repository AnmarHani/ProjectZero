# SPDX-License-Identifier: AGPL-3.0-only

"""What the time on the requests of a department costs. Who sets the rate sees the cost, and nobody else."""

from decimal import Decimal

from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPARTMENT, DEPT_SETTINGS_MANAGE
from projectzero.items import money
from projectzero.org import access
from projectzero.proj.budget_models import DepartmentRate


def _text(amount, currency):
    return f"{amount:.{money.decimals(currency)}f}"


def read(department_id):
    """`{amount, currency}`, with the organization's currency and no amount before there is a rate."""
    rate = DepartmentRate.objects.filter(department=department_id).first()
    if not rate:
        return {"amount": None, "currency": OrgSettings.get().currency}
    return {"amount": _text(rate.amount, rate.currency), "currency": rate.currency}


def put(department_id, amount, currency):
    """No amount takes the rate away."""
    if amount is None:
        DepartmentRate.objects.filter(department=department_id).delete()
    else:
        DepartmentRate.objects.update_or_create(
            department_id=department_id, defaults={"amount": amount, "currency": currency}
        )
    return read(department_id)


def cost(user_id, queue_project_id, minutes):
    """Of the time on one request, for who sets the rate. None for the others and where there is no rate."""
    rate = DepartmentRate.objects.filter(department__queue_project=queue_project_id).first()
    if not rate or not access.can(user_id, DEPT_SETTINGS_MANAGE, {DEPARTMENT: rate.department_id}):
        return None
    return {"amount": _text(rate.amount * minutes / Decimal(60), rate.currency), "currency": rate.currency}
