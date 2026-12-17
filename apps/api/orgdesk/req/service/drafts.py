# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction

from orgdesk.core.errors import Conflict, NotFound
from orgdesk.items import values
from orgdesk.req import queues, types
from orgdesk.req.content import issue
from orgdesk.req.models import Request, Status
from orgdesk.req.service.base import locked


@transaction.atomic
def create_draft(user, type_id, title="", answers=None):
    """Only its requester knows of it. It has its number from now on."""
    type = types.submittable_by(user.id).filter(id=type_id).first()
    if type is None:
        raise NotFound()
    request = Request(
        issue=issue.create(type.department.queue_project, type.item_type, title, user),
        type=type,
        department=type.department,
        requester=user,
        submitted_by=user,
        status=queues.status(type.department_id, Status.Standard.DRAFT),
    )
    request.save(force_insert=True)
    _save_answers(request, answers)
    return request


def save_draft(user, request_id, title=None, answers=None):
    """What is not given stays as it is, and so does the answer to a question that is not in `answers`."""
    with locked(request_id, user.id) as request:
        if not (is_editable(request, user.id) or is_sent_back(request, user.id)):
            raise Conflict("not_editable", message_key="requests.not_editable")
        # Also without a new title, because the item shows when it was last changed.
        issue.set_title(request, request.issue.name if title is None else title)
        _save_answers(request, answers)
    return request


def is_editable(request, user_id):
    return request.status.standard == Status.Standard.DRAFT and is_theirs(request, user_id)


def is_sent_back(request, user_id):
    """An approver wants something changed. Whoever sent it can do that and send it again."""
    return request.status.standard == Status.Standard.CHANGES_REQUESTED and is_theirs(request, user_id)


def is_theirs(request, user_id):
    """They asked for it, or somebody sent it for them, or they sent it for somebody."""
    return user_id in (request.requester_id, request.submitted_by_id)


def _save_answers(request, answers):
    """The questions of a draft are those of the form as it is published now, and then those it was sent with. What is
    missing is asked for when it is sent."""
    if answers:
        version = request.type_version or request.type.current_version
        values.set(request.pk, answers, types.questions_of(version.definition), check_required=False)
