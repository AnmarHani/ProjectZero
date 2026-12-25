# SPDX-License-Identifier: AGPL-3.0-only

from django.db import IntegrityError
from django.utils import timezone

from projectzero.core import audit
from projectzero.core.errors import Conflict, Invalid
from projectzero.items import values
from projectzero.req import events, queues, types
from projectzero.req.content import files
from projectzero.req.models import Request, Status
from projectzero.req.service import approval
from projectzero.req.service.base import locked, set_status
from projectzero.req.service.drafts import is_for_another, is_theirs, to_save

Standard = Status.Standard

CANCELLABLE = {
    Standard.DRAFT,
    Standard.WAITING_FOR_APPROVAL,
    Standard.CHANGES_REQUESTED,
    Standard.OPEN,
    Standard.IN_PROGRESS,
    Standard.WAITING_FOR_REQUESTER,
}

audit.register_action("request.submitted", "request", keys=("type", "version", "requester_id"))
audit.register_action("request.cancelled", "request", keys=("type", "version", "requester_id"))


def submit(user, request_id, key=None):
    """Send a draft. `key` names one press of the button: whoever sends again with the same key gets the request that
    was sent the first time, whichever draft they name."""
    try:
        return _submit(user, request_id, key)
    except IntegrityError:
        # Two drafts, one key, at the same moment. The database let one of them through.
        if first := sent_with(user, key):
            return first
        raise


def _submit(user, request_id, key):
    with locked(request_id, user.id) as request:
        if first := sent_with(user, key):
            return first
        if request.submitted_at:
            raise Conflict("already_submitted", message_key="requests.already_submitted")
        if request.status.standard != Standard.DRAFT:
            raise Conflict("not_editable", message_key="requests.not_editable")
        # Read again: it may have been retired since, or the person taken off its list. The draft stays.
        type = types.submittable_by(user.id, is_for_another(user.id, request.requester_id))
        type = type.filter(id=request.type_id).first()
        if type is None:
            raise Conflict("type_closed", message_key="requests.type_closed")
        if not (request.asker and request.asker.is_active):
            raise Conflict("requester_left", message_key="requests.requester_left")
        check_answers(request, types.definition(type))

        request.type_version = type.current_version
        request.admins_can_read = type.admins_can_read
        request.submitted_at = timezone.now()
        request.idempotency_key = key
        request.save()
        record("request.submitted", request, user)
        events.emit("submitted", request, user)
        approval.start(request, user)
    return request


def cancel(user, request_id):
    with locked(request_id, user.id) as request:
        if not can_cancel(request, user.id):
            raise Conflict("cannot_cancel", message_key="requests.cannot_cancel")
        # Nothing is recorded about a draft, because nobody else knows of it.
        if request.submitted_at:
            record("request.cancelled", request, user)
        else:
            files.delete(files.of(request))
        set_status(request, Standard.CANCELLED, user)
    return request


def can_cancel(request, user_id):
    return request.status.standard in CANCELLABLE and is_theirs(request, user_id)


def sent_with(user, key):
    return key and Request.objects.visible_to(user.id).filter(submitted_by=user, idempotency_key=key).first()


def check_answers(request, definition):
    """Everything that is missing or wrong, the title too, by the form of this version."""
    answers, questions = to_save(request, definition, values.read([request.pk])[request.pk])
    wrong = {}
    if not request.issue.name.strip():
        wrong["title"] = "required"
    try:
        values.set(request.pk, answers, questions, check_required=True)
    except Invalid as refused:
        wrong |= refused.details["fields"]
    if wrong:
        raise Invalid("invalid_answers", {"fields": wrong}, message_key="fields.errors.invalid_answers")
    files.delete_unused_answers(request)


def record(action, request, user, reason=None):
    for_whom = {} if request.requester_id == request.submitted_by_id else {"requester_id": request.requester_id}
    audit.record(
        action,
        actor=user,
        target_id=request.pk,
        target_ref=queues.number(request.issue),
        department_id=request.department_id,
        private=True,
        after={"type": request.type_id, "version": request.type_version.number, **for_whom},
        reason=reason,
    )
