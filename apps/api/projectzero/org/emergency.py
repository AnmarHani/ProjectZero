# SPDX-License-Identifier: AGPL-3.0-only

"""Emergency access: an org admin reads one item for a day, for a reason that its managers are told.

    emergency.grant(huda, item, "Sara is ill and the client asks for the contract")

It is no membership, so Plane's own addresses stay closed. Only `views/item_view.py` shows the item, and a request is
shown on its own page.
"""

import re
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from projectzero.core import audit, hooks, jobs, notify
from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.permissions import ORGANIZATION, ORG_ACCESS_MANAGE, ORG_EMERGENCY_USE
from projectzero.core.models import OrgSettings
from projectzero.org import access, changes
from projectzero.org.access import managers, places, read
from projectzero.org.models import Department, ItemAccess
from plane.db.models import Issue

GRANTED, OPENED, EXPIRE = "emergency_access.granted", "emergency_access.item_opened", "emergency_access.expire"
ENDED = "emergency_access.ended"
NO_MANAGER = "emergency_access.no_manager"
audit.register_action(GRANTED, "work_item", keys=("expires_at", "admins_notified"), reason_required=True)
audit.register_action(ENDED, "work_item")
audit.register_action(OPENED, "work_item")
notify.register_kind(GRANTED)
notify.register_kind(NO_MANAGER, about_item=False, needs_action=True)

ONE_VISIT = timedelta(minutes=5)
NUMBER = re.compile(r"([^\W_]{1,12})-([0-9]{1,9})")


def find(number):
    """The item of a project with this number, such as WEB-17, or None. The number of a request finds nothing."""
    asked = NUMBER.fullmatch(number)
    return asked and (
        Issue.objects.filter(project__in=places.projects(), project__identifier=asked[1].upper(), sequence_id=asked[2])
        .select_related("project")
        .first()
    )


def find_any(number):
    """As `find`, and the item of a request that was sent, such as IT-142."""
    return find(number) or hooks.call("sent_request", number)


def grant(actor, issue, reason):
    """Let the actor read the item from now on, and tell the managers of its project, or of the department that a
    request was sent to."""
    about, department_id = _about(issue), _department(issue)
    with changes.change(actor, reason) as ch:
        if not access.can(actor.id, ORG_EMERGENCY_USE, {ORGANIZATION: True}):
            raise Refused()
        if access.can_open(actor.id, issue.id):
            details = {"number": about["target_ref"], "kind": kind_of(issue)}
            raise Conflict("already_open", details, message_key="emergency.already_open")
        expires_at = ch.started_at + timedelta(hours=settings.PZ_EMERGENCY_HOURS)
        row = ItemAccess(issue=issue, user=actor, granted_by=actor, reason=ch.reason, expires_at=expires_at)
        row.save()
        recipients = (
            managers.department_managers(department_id)
            if department_id
            else managers.project_managers(issue.project_id)
        )
        after = {"expires_at": expires_at}
        if recipients:
            until = expires_at.astimezone(ZoneInfo(OrgSettings.get().timezone))
            notify.send(
                GRANTED,
                recipients,
                item_id=issue.id,
                title_key="emergency.granted_title",
                text_key="emergency.granted_text",
                params={
                    "name": actor.display_name,
                    "number": about["target_ref"],
                    "until": until.strftime("%Y-%m-%d %H:%M"),
                    "reason": ch.reason,
                },
                open={"type": "request", "id": str(issue.id), "number": about["target_ref"]}
                if department_id
                else {"type": "work_item"},
            )
        else:
            # An organization admin may know about the event but not read the item or its reason.
            org = {ORGANIZATION: True}
            others = (read.holders(ORG_ACCESS_MANAGE, org) & read.holders(ORG_EMERGENCY_USE, org)) - {actor.id}
            after["admins_notified"] = len(others)
            notify.send(
                NO_MANAGER,
                others,
                place=org,
                title_key=f"emergency.{'department_without' if department_id else 'no'}_manager_title",
                text_key=f"emergency.{'department_without' if department_id else 'no'}_manager_text",
                params={"name": actor.display_name},
            )
        ch.audit(GRANTED, **about, after=after)
        jobs.enqueue(EXPIRE, {"access": str(row.id)}, run_at=expires_at)
    return row


def use(user, issue, part=False):
    """Record each emergency opening. An embedded file is part of that read. `part`: what the page of the item asks for
    beside it, such as the comments, is one opening with the item, and one of its own when it is asked for alone."""
    with transaction.atomic():
        row = read.emergency_access(user.id).filter(issue=issue).select_for_update().order_by("expires_at").last()
        if row and not (part and _has_just_opened(user, issue)):
            audit.record(OPENED, actor=user, **_about(issue))
    return row


def _has_just_opened(user, issue):
    since = timezone.now() - ONE_VISIT
    return AuditEntry.objects.filter(actor_id=user.id, action=OPENED, target_id=str(issue.id), at__gte=since).exists()


def end(actor, issue):
    """Only the person who opened the item may give it back."""
    with changes.change(actor) as ch:
        rows = read.emergency_access(actor.id).filter(issue=issue)
        if not rows.update(expires_at=ch.started_at):
            raise NotFound()
        ch.audit(ENDED, **_about(issue))
        if not access.can_open(actor.id, issue.id):
            notify.forget(actor.id, item_id=issue.id)


def kind_of(issue):
    """Which page shows it."""
    return "request" if _department(issue) else "work_item"


def _department(issue):
    """The one whose requests are in this project, or None for a project of people."""
    return Department.objects.filter(queue_project=issue.project_id).values_list("id", flat=True).first()


def _about(issue):
    department_id = _department(issue)
    place = {"department_id": department_id} if department_id else {"project_id": issue.project_id}
    return {"target_id": issue.id, "target_ref": number_of(issue), **place}


def number_of(issue):
    return f"{issue.project.identifier}-{issue.sequence_id}"


@jobs.handler(EXPIRE)
def _expire(payload):
    """The access has ended by itself. This takes away what the person was told about the item meanwhile."""
    row = ItemAccess.objects.filter(id=payload["access"]).first()
    if row and not access.can_open(row.user_id, row.issue_id):
        notify.forget(row.user_id, item_id=row.issue_id)
