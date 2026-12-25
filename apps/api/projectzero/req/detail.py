# SPDX-License-Identifier: AGPL-3.0-only

"""One request with everything that its page shows."""

import re
from uuid import UUID

from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.items import values
from projectzero.org import service_accounts
from projectzero.req import actions, answers, conditions, portal, queues, readers, rows, types
from projectzero.req.models import Request
from projectzero.req.service import purge, ratings

NUMBER = re.compile(r"([A-Za-z0-9]{2,6})-([0-9]{1,9})")

_more = []


def register_pz(fn):
    """As `rows.register_pz`, for what is shown of one request and not in a list."""
    _more.append(fn)
    return fn


def find(user_id, ref):
    """The request with this ID or number, such as `IT-142`, if the person may open it."""
    found = Request.objects.visible_to(user_id)
    if number := NUMBER.fullmatch(ref):
        found = found.filter(department__code=number[1].upper(), issue__sequence_id=number[2])
    else:
        try:
            found = found.filter(pk=UUID(ref))
        except ValueError:
            raise NotFound() from None
    if request := found.first():
        return request
    raise NotFound()


def _looks_after(request):
    sent = request.submitted_by
    if sent and sent.is_bot:
        return service_accounts.responsible_for(sent.id)
    return None if sent in (request.sender, request.requester) else sent


def detail(request, user_id):
    """Its row with more. The answers are shown in the form they were given in, those of a draft in the form as it is
    published now."""
    locale = i18n.current_locale()
    version = request.type_version or request.type.current_version
    allowed = actions.of(request, user_id)
    rating, may_rate = ratings.for_detail(request, user_id)
    if may_rate:
        allowed = sorted([*allowed, "rate"])
    [row] = rows.rows(Request.objects.visible_to(user_id).filter(pk=request.pk), user_id)
    pz = {
        "answers": _answers(request, version.definition, locale),
        "form": None,
        "route": [],
        "readers": readers.of(request, user_id),
        "actions": allowed,
        "rating": rating,
        "submitted_at": request.submitted_at,
        "opened_at": request.opened_at,
        "resolved_at": request.resolved_at,
        "closed_at": request.closed_at,
        "type_version": version.number,
        "submitted_by": None if request.sender == request.requester else rows.person(request.sender),
        # Who answers for it beside its requester, if none of the names above says so.
        "looked_after_by": rows.person(_looks_after(request)),
    }
    readable = Request.objects.visible_to(user_id).select_related("issue__project").order_by("created_at", "pk")
    before = readable.filter(pk=request.reopened_from_id).first()
    pz["asked_before"] = before and queues.number(before.issue)
    pz["asked_again"] = [queues.number(one.issue) for one in readable.filter(reopened_from=request)]
    if "edit" in allowed:
        known = conditions.of_requester(request.asker_id)
        pz["form"] = portal.form(version.definition, locale, user_id, known)
        pz["steps"] = portal.steps(version.definition, request.department, user_id, known)
    asked = purge.asked(request, user_id)
    pz["deletion"] = asked and {"by": rows.person(asked.asked_by), "at": asked.created_at, "reason": asked.reason}
    rows.merge(row["pz"], pz, *(fn([request], user_id).get(request.pk) for fn in _more))
    return {**row, "description_html": ""}


def _answers(request, definition, locale):
    """Every question that was asked, also those without an answer. Those that left the form are not shown."""
    given = values.read([request.pk])[request.pk]
    asked, _ = conditions.asked(definition["form"], given, conditions.of_requester(request.asker_id))
    # The priority and the department of the requester can change later, and what was answered stays.
    keys = {question["key"] for question in asked}
    questions = [one for one in types.questions_of(definition) if one["key"] in keys or one["field_id"] in given]
    keys = {question["key"] for question in questions}
    words, files = answers.in_words(questions, given, locale), answers.files(questions, given)

    def label(texts):
        return i18n.label(texts["en"], texts["ar"], locale)

    return [
        {
            "section": label(section["title"]),
            "items": [
                {
                    **{key: question[key] for key in ("key", "field_id", "type")},
                    "label": label(question["label"]),
                    "value": given.get(question["field_id"]),
                    "display": words.get(question["field_id"], given.get(question["field_id"], "")),
                    "config": question.get("config") or {},
                    "files": files.get(question["field_id"], []),
                }
                for question in section["questions"]
                if question["key"] in keys
            ],
        }
        for section in definition["form"]["sections"]
        if keys & {question["key"] for question in section["questions"]}
    ]
