# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction

from projectzero.core import hooks
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.items import values
from projectzero.org import automation_account, service_accounts
from projectzero.req import conditions, queues, types
from projectzero.req.content import files, issue
from projectzero.req.models import Request, Status
from projectzero.req.service.base import locked


@transaction.atomic
def create_draft(user, type_id, title="", answers=None, requester=None):
    """Only who writes it knows of it, also when it is for somebody else. It has its number from now on."""
    requester = requester or user
    type = types.submittable_by(user.id, is_for_another(user.id, requester.id)).filter(id=type_id).first()
    if type is None:
        raise NotFound()
    request = Request(
        issue=issue.create(type.department.queue_project, type.item_type, title, user),
        type=type,
        department=type.department,
        requester=requester,
        submitted_by=user,
        status=queues.status(type.department_id, Status.Standard.DRAFT),
    )
    request.save(force_insert=True)
    _save_answers(request, answers, user)
    return request


@transaction.atomic
def ask_again(user, request_id):
    """A draft with the answers of a closed request, for the same person. Files are not taken along. Pressing the button
    again finds the draft that is there."""
    with locked(request_id, user.id) as before:
        if not is_theirs(before, user.id):
            raise Refused()
        if before.status.standard != Status.Standard.CLOSED:
            raise Conflict("not_closed", message_key="requests.not_closed")
        if not may_ask_again(before, user.id):
            raise Conflict("type_closed", message_key="requests.type_gone")
        theirs = Request.objects.visible_to(user.id).filter(submitted_by=user, reopened_from=before)
        if made := theirs.filter(status__standard=Status.Standard.DRAFT).first():
            return made
        # What an automation sent for nobody, a person asks again for themselves.
        requester = None if before.requester_id == automation_account.ID else before.requester
        request = create_draft(user, before.type_id, before.issue.name, requester=requester)
        request.reopened_from = before
        request.save(update_fields=["reopened_from", "updated_at"])
        _copy_answers(before, request, user)
    return request


def may_ask_again(request, user_id):
    return (
        request.status.standard == Status.Standard.CLOSED
        and is_theirs(request, user_id)
        and types.submittable_by(user_id, is_for_another(user_id, request.requester_id))
        .filter(id=request.type_id)
        .exists()
    )


def save_draft(user, request_id, title=None, answers=None, requester=None):
    """What is not given stays as it is, and so does the answer to a question that is not in `answers`."""
    with locked(request_id, user.id) as request:
        if not (is_editable(request, user.id) or is_sent_back(request, user.id)):
            raise Conflict("not_editable", message_key="requests.not_editable")
        if requester and requester.id != request.requester_id:
            # Whom it is for stands once it was sent: others have read and decided about it.
            if request.submitted_at or not types.submittable_by(user.id, is_for_another(user.id, requester.id)).filter(
                id=request.type_id
            ):
                raise Conflict("not_for_them", message_key="requests.not_for_them")
            request.requester = requester
            request.save(update_fields=["requester", "updated_at"])
        before = _written(request)
        # Also without a new title, because the item shows when it was last changed.
        issue.set_title(request, request.issue.name if title is None else title)
        _save_answers(request, answers, user)
        if request.submitted_at:
            # Others have read it, so its history says what is different now.
            after = _written(request)
            for name in sorted(before.keys() | after.keys()):
                if before.get(name) != after.get(name):
                    issue.log(request, user, issue.ANSWER, None, name)
    return request


def is_editable(request, user_id):
    return request.status.standard == Status.Standard.DRAFT and is_theirs(request, user_id)


def is_sent_back(request, user_id):
    """An approver wants something changed. Whoever sent it can do that and send it again."""
    return request.status.standard == Status.Standard.CHANGES_REQUESTED and is_theirs(request, user_id)


def is_for_another(user_id, requester_id):
    """Whether it takes the permission to ask for others. An automation that sends for nobody does not need it."""
    return requester_id not in (user_id, automation_account.ID)


def is_theirs(request, user_id):
    """They asked for it, or somebody sent it for them, or they sent it for somebody, or they look after the service
    account that sent it."""
    if user_id in (request.requester_id, request.submitted_by_id):
        return True
    return request.submitted_by_id in service_accounts.looked_after_by(user_id)


def _written(request):
    """The title and the answers, by the ID of their field."""
    return {"title": request.issue.name, **values.read([request.pk])[request.pk]}


def _save_answers(request, answers, user):
    """The questions of a draft are those of the form as it is published now, and then those it was sent with. What is
    missing is asked for when it is sent."""
    if answers:
        version = request.type_version or request.type.current_version
        answers, questions = to_save(request, version.definition, answers)
        _check_departments(request, answers, questions, user)
        values.set(request.pk, answers, questions, check_required=False)
        files.delete_unused_answers(request)


def to_save(request, definition, answers):
    """`(answers, questions)` for `values.set`: with these answers over the stored ones, a question that is not asked
    loses its answer and needs none."""
    given = values.read([request.pk])[request.pk] | answers
    asked, _ = conditions.asked(definition["form"], given, conditions.of_requester(request.asker_id))
    questions = types.questions_of(definition)
    hidden = {one["field_id"] for one in questions} - {one["field_id"] for one in asked}
    return answers | dict.fromkeys(hidden & given.keys()), [
        {**one, "required": one["required"] and one["field_id"] not in hidden} for one in questions
    ]


def _copy_answers(before, request, user):
    """What no longer fits the form is left out."""
    files_in = {one["field_id"] for one in types.questions_of(before.type_version.definition) if "file" in one["type"]}
    given = values.read([before.pk])[before.pk]
    answers = {field_id: value for field_id, value in given.items() if field_id not in files_in}
    while answers:
        try:
            return _save_answers(request, answers, user)
        except Invalid as refused:
            answers = {
                field_id: value for field_id, value in answers.items() if field_id not in refused.details["fields"]
            }


def _check_departments(request, answers, questions, user):
    """One that the person may not know by name is refused like one that does not exist."""
    given = {one["field_id"]: answers.get(one["field_id"]) for one in questions if one["type"] == "department"}
    before = values.read([request.pk], given)[request.pk] if any(given.values()) else {}
    new = {field_id: str(id) for field_id, id in given.items() if id and str(id) != before.get(field_id)}
    if new:
        known = {str(id) for id in hooks.call("known_departments", user.id).values_list("id", flat=True)}
        if wrong := {field_id: "unknown_department" for field_id, id in new.items() if id not in known}:
            raise Invalid("invalid_answers", {"fields": wrong}, message_key="fields.errors.invalid_answers")
