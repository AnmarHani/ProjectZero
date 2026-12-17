# SPDX-License-Identifier: AGPL-3.0-only

"""One request with everything that its page shows."""

import re
from uuid import UUID

from orgdesk.core import i18n
from orgdesk.core.errors import NotFound
from orgdesk.items import values
from orgdesk.req import actions, portal, readers, rows
from orgdesk.req.models import Request

NUMBER = re.compile(r"([A-Za-z0-9]{2,6})-([0-9]{1,9})")

_more = []


def register_od(fn):
    """As `rows.register_od`, for what is shown of one request and not in a list."""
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


def detail(request, user_id):
    """Its row with more. The answers are shown in the form they were given in, those of a draft in the form as it is
    published now."""
    locale = i18n.current_locale()
    version = request.type_version or request.type.current_version
    allowed = actions.of(request, user_id)
    [row] = rows.rows(Request.objects.visible_to(user_id).filter(pk=request.pk), user_id)
    od = {
        "answers": _answers(request, version.definition, locale),
        "form": portal.form(version.definition, locale) if "edit" in allowed else None,
        "route": [],
        "readers": readers.of(request, user_id),
        "actions": allowed,
        "submitted_at": request.submitted_at,
        "opened_at": request.opened_at,
        "resolved_at": request.resolved_at,
        "closed_at": request.closed_at,
        "type_version": version.number,
        "submitted_by": None if request.submitted_by == request.requester else rows.person(request.submitted_by),
    }
    rows.merge(row["od"], od, *(fn([request], user_id).get(request.pk) for fn in _more))
    return {**row, "description_html": ""}


def _answers(request, definition, locale):
    """Every question of the form, also those without an answer. Those that left the form are not shown."""
    given = values.read([request.pk])[request.pk]

    def label(texts):
        return i18n.label(texts["en"], texts["ar"], locale)

    def display(question, value):
        match question["type"]:
            case _ if value is None:
                return ""
            case "checkbox":
                return i18n.t("requests.yes" if value else "requests.no", locale)
            case "dropdown":
                return next((label(each["label"]) for each in question["options"] if each["id"] == value), "")
        return value

    return [
        {
            "section": label(section["title"]),
            "items": [
                {
                    **{key: question[key] for key in ("key", "field_id", "type")},
                    "label": label(question["label"]),
                    "value": given.get(question["field_id"]),
                    "display": display(question, given.get(question["field_id"])),
                }
                for question in section["questions"]
            ],
        }
        for section in definition["form"]["sections"]
    ]
