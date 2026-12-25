# SPDX-License-Identifier: AGPL-3.0-only

"""The answers of a request in words: people, departments and options by name."""

from projectzero.core import i18n
from projectzero.items import fields, item_values
from projectzero.org.models import Department
from plane.db.models import User

JOIN = {"en": ", ", "ar": "، "}


def _ids(questions, given, kind):
    of = {one["field_id"] for one in questions if fields.ONE_OF.get(one["type"], one["type"]) == kind}
    held = [value for field_id, value in given.items() if field_id in of]
    return {one for value in held for one in (value if isinstance(value, list) else [value])}


def in_words(questions, given, locale):
    """`{field_id: text}` of what needs a name to be read. `given` is `{field_id: value}`. Numbers, amounts, dates and
    texts say what they are, and files are in `files`."""
    people = User.objects.filter(id__in=_ids(questions, given, "person")).values_list("id", "display_name")
    names = {str(id): name for id, name in people}
    departments = Department.objects.labelled(locale).filter(id__in=_ids(questions, given, "department"))
    names |= {str(one.id): one.label for one in departments}
    found = {}
    for question in questions:
        value = given.get(question["field_id"])
        if value is None:
            continue
        match question["type"]:
            case "checkbox":
                found[question["field_id"]] = i18n.t("requests.yes" if value else "requests.no", locale)
            case "dropdown" | "labels" | "person" | "people" | "department":
                called = names | {
                    each["id"]: i18n.label(each["label"]["en"], each["label"]["ar"], locale)
                    for each in question["options"]
                }
                chosen = value if isinstance(value, list) else [value]
                found[question["field_id"]] = JOIN[locale].join(called[one] for one in chosen if one in called)
    return found


def files(questions, given):
    """`{field_id: [{id, name, size}]}`"""
    there = item_values.files_of(_ids(questions, given, "file"))
    return {
        one["field_id"]: [there[id] for id in (value if isinstance(value, list) else [value]) if id in there]
        for one in questions
        if one["type"] in ("file", "files") and (value := given.get(one["field_id"]))
    }
