# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction
from django.utils import timezone

from orgdesk.core import jobs
from orgdesk.req.models import Request, Status
from orgdesk.req.service import lifecycle


@jobs.handler("req.close_resolved", merge=lambda queued, new: new)
@transaction.atomic
def close_resolved(payload):
    """Nothing to do if its requester has answered."""
    requests = Request.objects.system("close a resolved request after the waiting time").select_for_update(of=("self",))
    request = requests.filter(pk=payload["request"]).first()
    if request is None or request.status.standard != Status.Standard.RESOLVED:
        return
    if request.resolved_at.isoformat() != payload["resolved_at"]:
        return
    if timezone.now() < request.resolved_at + lifecycle.CLOSE_AFTER:
        # It was reopened and resolved again while this job was waiting, and the job kept its time.
        lifecycle.close_later(request)
    else:
        lifecycle.close(request)
