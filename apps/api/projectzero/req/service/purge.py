# SPDX-License-Identifier: AGPL-3.0-only

"""One request is deleted for good, with its files, comments and decisions. An org admin asks for it with a reason, and
another person, who manages the department, agrees. The audit log keeps the number, both names and the reason.

The ended requests of a department go the same way, all that ended before a day: a manager asks, and another manager
or an org admin agrees. A job deletes them, and the audit log keeps how many, the day and both names."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from django.db.models.functions import Coalesce

from projectzero.core import audit, jobs, notify
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_ACCESS_MANAGE, ORGANIZATION
from projectzero.org import access
from projectzero.org.access import managers
from projectzero.org.models import Department
from projectzero.req import events, queues, visibility
from projectzero.req.content import files, issue
from projectzero.req.models import Decision, Deletion, Purge, Request, Status
from projectzero.req.service.base import locked

audit.register_action("request.deletion_asked", "request", reason_required=True)
audit.register_action("request.kept", "request")
audit.register_action("request.purged", "request", keys=("asked_by",), reason_required=True)
audit.register_action("department.purge_asked", "department", keys=("ended_before",))
audit.register_action("department.purge_kept", "department", keys=("ended_before",))
audit.register_action("department.purged", "department", keys=("ended_before", "requests", "asked_by"))

Standard = Status.Standard
ENDED = (Standard.RESOLVED, Standard.CLOSED, Standard.REJECTED, Standard.CANCELLED)
PURGE = "req.purge"


def ask(user, number, reason):
    """They need not be able to open it, and learn nothing of it here."""
    with transaction.atomic():
        found = visibility.sent(number)
        if found is None:
            raise NotFound()
        request = Request.objects.system("ask to delete it").select_for_update(of=("self",)).get(pk=found.pk)
        if not any(_opens(id, request) for id in managers.department_managers(request.department_id) - {user.id}):
            raise _conflict("nobody_agrees")
        if Deletion.objects.of(request).exists():
            raise _conflict("deletion_asked")
        Deletion(request=request, asked_by=user, reason=reason).save()
        _record("deletion_asked", request, user, reason=reason)
        events.emit("deletion_asked", request, user)


def _opens(user_id, request):
    """Whoever agrees has to see what goes. A role can hold the one permission without the other."""
    return bool(visibility.lines(user_id, request) - {"emergency"})


def asked(request, user_id):
    """What the managers of the department read about it. Nobody else learns that somebody asked."""
    if user_id not in managers.department_managers(request.department_id):
        return None
    return Deletion.objects.of(request).select_related("asked_by").first()


def may_agree(request, user_id):
    found = asked(request, user_id)
    return found is not None and found.asked_by_id != user_id


def keep(user, request_id):
    with locked(request_id, user.id) as request:
        found = _found(request, user)
        found.delete()
        _record("kept", request, user)
        events.emit("kept", request, user, asked_by=found.asked_by)


def agree(user, request_id):
    with locked(request_id, user.id) as request:
        found = _found(request, user)
        if found.asked_by_id == user.id:
            raise Refused()
        _record("purged", request, user, reason=found.reason, after={"asked_by": found.asked_by_id})
        # The last moment at which there is something to tell about.
        events.emit("purged", request, user, asked_by=found.asked_by)
        _delete(request)


def _delete(request):
    """With what notices and automations kept of it. Notices that it was deleted name no item, so they stay."""
    notify.forget(None, item_id=request.pk)
    events.emit("deleted", request)
    files.delete(files.all_of(request))
    _delete_decisions(request)
    issue.delete(request)


def _found(request, user):
    found = asked(request, user.id)
    if found is None:
        if user.id not in managers.department_managers(request.department_id):
            raise Refused()
        raise _conflict("deletion_not_asked")
    return found


def _delete_decisions(request):
    """The database refuses that (guard G5) unless it is told that the whole request goes."""
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL projectzero.purge = 'on'")
        Decision.objects.of(request).delete()
        cursor.execute("SET LOCAL projectzero.purge = 'off'")


def _record(name, request, user, **more):
    audit.record(
        f"request.{name}",
        actor=user,
        target_id=request.pk,
        target_ref=queues.number(request.issue),
        department_id=request.department_id,
        private=True,
        **more,
    )


def _conflict(code):
    return Conflict(code, message_key=f"requests.{code}")


def ended(department_id, before):
    """The requests that ended before the day began. Never an open one, nor a draft, not even a cancelled draft. A
    request ended when it was closed or resolved; one that was turned down or withdrawn keeps no such time, so its last
    change counts."""
    start = datetime.combine(before, time.min, ZoneInfo(OrgSettings.get().timezone))
    rows = Request.objects.system("count and delete what ended long ago, for the managers of the department")
    rows = rows.filter(department=department_id, status__standard__in=ENDED, submitted_at__isnull=False)
    return rows.alias(ended_at=Coalesce("closed_at", "resolved_at", "updated_at")).filter(ended_at__lt=start)


def purge_state(user, department_id, before=None):
    """What the settings of the department show: how many ended before the day, and what was asked."""
    department = _department(user, department_id)
    found = Purge.objects.filter(department=department).select_related("asked_by").first()
    asked = found and {
        "before": found.before,
        "count": ended(department.id, found.before).count(),
        "by": {"id": found.asked_by_id, "display_name": found.asked_by.display_name},
        "agreed": found.agreed_by_id is not None,
    }
    waits = found is not None and found.agreed_by_id is None
    may = {
        "ask": found is None and user.id in managers.department_managers(department.id),
        "agree": waits and found.asked_by_id != user.id,
        "keep": waits,
    }
    return {
        "count": None if before is None else ended(department.id, before).count(),
        "asked": asked,
        "may": [word for word, allowed in may.items() if allowed],
    }


def ask_purge(user, department_id, before):
    with transaction.atomic():
        department = _department(user, department_id, lock=True)
        if user.id not in managers.department_managers(department.id):
            raise Refused()
        if Purge.objects.filter(department=department).exists():
            raise _conflict("purge_asked")
        if not (others := _answering(department.id) - {user.id}):
            raise _conflict("nobody_agrees")
        Purge.objects.create(department=department, before=before, asked_by=user)
        _record_purge("purge_asked", department, user, before)
        notify.send(
            "request.deletion",
            others,
            place={"department": department.id},
            title_key="request_notices.purge_asked_title",
            text_key="request_notices.purge_asked_text",
            params={"name": user.display_name, "department": department.code, "day": before.isoformat()},
            open={"type": "settings", "page": f"departments/{department.id}"},
        )


def keep_purge(user, department_id):
    with transaction.atomic():
        found = _waiting(user, department_id)
        found.delete()
        _record_purge("purge_kept", found.department, user, found.before)


def agree_purge(user, department_id):
    with transaction.atomic():
        found = _waiting(user, department_id)
        if found.asked_by_id == user.id:
            raise Refused()
        found.agreed_by = user
        found.save(update_fields=["agreed_by", "updated_at"])
        jobs.enqueue(PURGE, {"purge": str(found.id)})


@jobs.handler(PURGE)
@transaction.atomic
def _purge_agreed(payload):
    """All in one transaction with the row, so that a second run finds nothing to do and the log has one entry."""
    found = Purge.objects.select_for_update().filter(pk=payload["purge"]).exclude(agreed_by=None).first()
    if found is None:
        return
    delete_ended(found.department, found.before, found.agreed_by, found.asked_by_id)
    found.delete()


def delete_ended(department, before, actor, asked_by=None):
    """Deletes them for good and returns how many. Call it in a transaction."""
    count = 0
    for request in ended(department.id, before).select_for_update(of=("self",)):
        _delete(request)
        count += 1
    after = {"requests": count} | ({"asked_by": asked_by} if asked_by else {})
    _record_purge("purged", department, actor, before, **after)
    return count


def _department(user, department_id, *, lock=False):
    """The managers of the department and the org admins, who may agree, see this. Others are refused."""
    if user.id not in _answering(department_id):
        raise Refused()
    rows = Department.objects.select_for_update() if lock else Department.objects
    return get_object_or_404(rows, id=department_id)


def _answering(department_id):
    return managers.department_managers(department_id) | access.holders(ORG_ACCESS_MANAGE, {ORGANIZATION: True})


def _waiting(user, department_id):
    department = _department(user, department_id)
    rows = Purge.objects.select_for_update().select_related("department")
    found = rows.filter(department=department, agreed_by=None).first()
    if found is None:
        raise _conflict("purge_not_asked")
    return found


def _record_purge(name, department, user, before, **after):
    audit.record(
        f"department.{name}",
        actor=user,
        target_id=department.id,
        department_id=department.id,
        after={"ended_before": before.isoformat(), **after},
    )
