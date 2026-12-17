# SPDX-License-Identifier: AGPL-3.0-only

from django.db import IntegrityError
from django.utils import timezone

from orgdesk.core import audit
from orgdesk.core.errors import Conflict, Invalid
from orgdesk.items import values
from orgdesk.req import events, queues, types
from orgdesk.req.models import Request, Status
from orgdesk.req.service import approval
from orgdesk.req.service.base import locked, set_status
from orgdesk.req.service.drafts import is_theirs

Standard = Status.Standard

CANCELLABLE = {
    Standard.DRAFT,
    Standard.WAITING_FOR_APPROVAL,
    Standard.CHANGES_REQUESTED,
    Standard.OPEN,
    Standard.IN_PROGRESS,
    Standard.WAITING_FOR_REQUESTER,
}

audit.register_action("request.submitted", "request", keys=("type", "version"))
audit.register_action("request.cancelled", "request", keys=("type", "version"))


def submit(user, request_id, key=None):
    """Send a draft. `key` names one press of the button: whoever sends again with the same key gets the request that
    was sent the first time, whichever draft they name."""
    try:
        return _submit(user, request_id, key)
    except IntegrityError:
        # Two drafts, one key, at the same moment. The database let one of them through.
        if first := _sent_with(user, key):
            return first
        raise


def _submit(user, request_id, key):
    with locked(request_id, user.id) as request:
        if first := _sent_with(user, key):
            return first
        if request.submitted_at:
            raise Conflict("already_submitted", message_key="requests.already_submitted")
        if request.status.standard != Standard.DRAFT:
            raise Conflict("not_editable", message_key="requests.not_editable")
        # Read again: it may have been retired since, or the person taken off its list. The draft stays.
        type = types.submittable_by(user.id).filter(id=request.type_id).first()
        if type is None:
            raise Conflict("type_closed", message_key="requests.type_closed")
        _check_answers(request, type)

        request.type_version = type.current_version
        request.admins_can_read = type.admins_can_read
        request.submitted_at = timezone.now()
        request.idempotency_key = key
        request.save()
        _record("request.submitted", request, user)
        events.emit("submitted", request, user)
        approval.start(request, user)
    return request


def cancel(user, request_id):
    with locked(request_id, user.id) as request:
        if not can_cancel(request, user.id):
            raise Conflict("cannot_cancel", message_key="requests.cannot_cancel")
        # Nothing is recorded about a draft, because nobody else knows of it.
        if request.submitted_at:
            _record("request.cancelled", request, user)
        set_status(request, Standard.CANCELLED, user)
    return request


def can_cancel(request, user_id):
    return request.status.standard in CANCELLABLE and is_theirs(request, user_id)


def _sent_with(user, key):
    return key and Request.objects.visible_to(user.id).filter(submitted_by=user, idempotency_key=key).first()


def _check_answers(request, type):
    """Everything that is missing or wrong, the title too, by the form as it is published now."""
    answers, wrong = values.read([request.pk])[request.pk], {}
    if not request.issue.name.strip():
        wrong["title"] = "required"
    try:
        values.set(request.pk, answers, types.questions_of(types.definition(type)), check_required=True)
    except Invalid as refused:
        wrong |= refused.details["fields"]
    if wrong:
        raise Invalid("invalid_answers", {"fields": wrong}, message_key="fields.errors.invalid_answers")


def _record(action, request, user):
    audit.record(
        action,
        actor=user,
        target_id=request.pk,
        target_ref=queues.number(request.issue),
        department_id=request.department_id,
        private=True,
        after={"type": request.type_id, "version": request.type_version.number},
    )
