# SPDX-License-Identifier: AGPL-3.0-only

"""Emergency access: an org admin reads one item for a day, for a reason that its managers are told (FR-04.11).

    emergency.grant(huda, item, "Sara is ill and the client asks for the contract")

It is no membership, so Plane's own addresses stay closed. Only `views/item_view.py` shows the item.
"""

import re
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from orgdesk.core import audit, jobs, notify
from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.errors import Conflict
from orgdesk.core.models import OrgSettings
from orgdesk.org import access, changes
from orgdesk.org.access import managers, places, read
from orgdesk.org.models import ItemAccess
from plane.db.models import Issue

GRANTED, OPENED, EXPIRE = "emergency_access.granted", "emergency_access.item_opened", "emergency_access.expire"
audit.register_action(GRANTED, "work_item", keys=("expires_at",), reason_required=True)
audit.register_action(OPENED, "work_item")
notify.register_kind(GRANTED)

NUMBER = re.compile(r"([^\W_]{1,12})-([0-9]{1,9})")


def find(number):
    """The item of a project with this number, such as WEB-17, or None. The number of a request finds nothing."""
    asked = NUMBER.fullmatch(number)
    return asked and (
        Issue.objects.filter(project__in=places.projects(), project__identifier=asked[1].upper(), sequence_id=asked[2])
        .select_related("project")
        .first()
    )


def grant(actor, issue, reason):
    """Let the actor read the item from now on, and tell the managers of its project."""
    about = {"target_id": issue.id, "target_ref": number_of(issue), "project_id": issue.project_id}
    with changes.change(actor, reason) as ch:
        if access.can_open(actor.id, issue.id):
            details = {"number": about["target_ref"]}
            raise Conflict("already_open", details, message_key="emergency.already_open")
        expires_at = ch.started_at + timedelta(hours=settings.OD_EMERGENCY_HOURS)
        row = ItemAccess(issue=issue, user=actor, granted_by=actor, reason=ch.reason, expires_at=expires_at)
        row.save()
        ch.audit(GRANTED, **about, after={"expires_at": expires_at})
        until = expires_at.astimezone(ZoneInfo(OrgSettings.get().timezone))
        notify.send(
            GRANTED,
            managers.project_managers(issue.project_id),
            item_id=issue.id,
            title_key="emergency.granted_title",
            text_key="emergency.granted_text",
            params={
                "name": actor.display_name,
                "number": about["target_ref"],
                "until": until.strftime("%Y-%m-%d %H:%M"),
                "reason": ch.reason,
            },
            open={"type": "work_item"},
        )
        jobs.enqueue(EXPIRE, {"access": str(row.id)}, run_at=expires_at)
    return row


def use(user, issue):
    """The row through which the person reads the item now, or None. That they did is recorded once an hour."""
    with transaction.atomic():
        # Locked, so that two pages opened at once leave one entry.
        rows = read.emergency_access(user.id).filter(issue=issue).select_for_update()
        row = rows.order_by("expires_at").last()
        an_hour_ago = timezone.now() - timedelta(hours=1)
        earlier = AuditEntry.objects.filter(
            action=OPENED, actor_id=user.id, target_id=str(issue.id), at__gt=an_hour_ago
        )
        if row and not earlier.exists():
            audit.record(
                OPENED, actor=user, target_id=issue.id, target_ref=number_of(issue), project_id=issue.project_id
            )
    return row


def number_of(issue):
    return f"{issue.project.identifier}-{issue.sequence_id}"


@jobs.handler(EXPIRE)
def _expire(payload):
    """The access has ended by itself. This takes away what the person was told about the item meanwhile."""
    row = ItemAccess.objects.filter(id=payload["access"]).first()
    if row and not access.can_open(row.user_id, row.issue_id):
        notify.forget(row.user_id, item_id=row.issue_id)
