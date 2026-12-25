# SPDX-License-Identifier: AGPL-3.0-only

"""Everybody who may open one request, for the mentions in its comments. `visibility` asks the same of one person at a
time, and a test keeps the two equal."""

from projectzero.core.permissions import (
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    ORG_REQUESTS_READ_SHARED,
    ORGANIZATION,
    TYPE,
    TYPE_REQUESTS_READ,
)
from projectzero.org import access, people, service_accounts
from projectzero.req.models import Assignment
from projectzero.req.visibility import APPROVES


def of(request, *, private=False):
    """The IDs of the readers of a request that was sent, or of the private notes on it. Without those of emergency
    access, which is for reading once and brings no notices."""
    place = {TYPE: request.type_id}
    askers = {request.requester_id, request.submitted_by_id, *service_accounts.keepers(request.submitted_by_id)}
    work = access.holders(DEPT_REQUESTS_READ_ALL, place)
    if request.opened_at:
        work = work | access.holders(DEPT_REQUESTS_RESOLVE, place)
    asked = Assignment.objects.of(request)
    if private:
        found = work - askers - {id for pair in asked.values_list("approver_id", "stand_in_id") for id in pair}
    else:
        begun = asked.filter(state__in=APPROVES, step__activated_at__isnull=False)
        found = work | askers | set(begun.values_list("approver_id", flat=True))
        found |= set(Assignment.objects.stood_in().filter(request=request.pk).values_list("stand_in_id", flat=True))
        found |= access.holders(TYPE_REQUESTS_READ, place)
        if request.admins_can_read or request.shared_with_admins_at:
            found |= access.holders(ORG_REQUESTS_READ_SHARED, {ORGANIZATION: True})
    return set(people.active().filter(id__in=found - {None}).values_list("id", flat=True))
