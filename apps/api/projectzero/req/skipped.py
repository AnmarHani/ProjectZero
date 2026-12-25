# SPDX-License-Identifier: AGPL-3.0-only

"""Why a step was skipped, with what the page needs to say it: "Estimated price is not above 1,500 USD"."""

from projectzero.core import hooks, i18n
from projectzero.items import fields
from projectzero.items.query.conditions import listed
from projectzero.req import conditions, types
from plane.db.models import User


def why(request, step, user_id):
    """`{only_when, operands}`: conditions that all hold, and the questions in them by name. None says no more than that
    the step was skipped: the words would tell the person in which department somebody else is, or name a department
    that they do not know. The answers themselves are read by everybody who may open the request."""
    if not step.skip_reason:
        return None
    questions = {one["key"]: one for one in types.questions_of(request.type_version.definition)}
    tree, locale, operands = {"and": step.skip_reason}, i18n.current_locale(), {}
    for operand, lookup, raw in conditions.leaves(tree):
        if operand == conditions.DEPARTMENT and user_id != request.asker_id:
            return None
        question = conditions.KNOWN.get(operand) or questions[operand]
        ids = set(listed(raw)) if lookup == "in" else set()
        names = _names(question, ids, user_id, locale) if ids else {}
        if names.keys() != ids:
            return None
        said = operands.setdefault(
            operand,
            {
                "key": operand,
                "type": question["type"],
                "label": _text(question["label"], locale) if "label" in question else "",
                "config": question.get("config") or {},
                "options": [],
            },
        )
        said["options"] += [{"id": id, "label": name} for id, name in names.items()]
    return {"only_when": tree, "operands": list(operands.values())}


def _names(question, ids, user_id, locale):
    """`{id: name}` of what the condition asks for, without what the person may not know."""
    match fields.ONE_OF.get(question["type"], question["type"]):
        case "department":
            known = hooks.call("known_departments", user_id).labelled(locale).filter(id__in=ids)
            return {str(one.id): one.label for one in known}
        case "person":
            people = User.objects.filter(id__in=ids).values_list("id", "display_name")
            return {str(id): name for id, name in people}
    return {one["key"]: _text(one["label"], locale) for one in question["options"] if one["key"] in ids}


def _text(texts, locale):
    return i18n.label(texts["en"], texts["ar"], locale)
