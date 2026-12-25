# SPDX-License-Identifier: AGPL-3.0-only

"""When a question, a section or an approval step applies: `only_when`, a tree of conditions as filters have it, with
one condition in each leaf: `{"and": [{"price__gt": "1500"}, {"not": {"kind__in": "laptop,phone"}}]}`.

Before the `__` stands the key of a question, or what is known of the requester. An option is named by its key, a person
and a department by the ID. An answer that is empty, or that was never asked for, meets no condition but "is empty" and
"is not ticked". The browser reads the same trees in `conditions.ts`. `tests/conditions.json` holds both to one meaning.
"""

from datetime import date, datetime
from decimal import Decimal
from operator import eq, ge, gt, le, lt

from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.items import fields
from projectzero.items.query import dynamic
from projectzero.items.query.conditions import LOOKUPS, listed
from projectzero.items.query.tree import MOST_CONDITIONS
from projectzero.org.models import DepartmentMember

# What stands for the requester, and the type of question that it is compared like. The priority of the request is not
# here: whoever works on it sets that, long after its questions and steps were worked out.
DEPARTMENT = "@department"
KNOWN = {DEPARTMENT: {"type": "department", "options": []}}
MOST_DEPTH, LONGEST_VALUE = 3, 4000
_COMPARED = {"exact": eq, "gt": gt, "gte": ge, "lt": lt, "lte": le}
_NUMBERS, _DAYS = ("number", "money", "rating"), ("date", "datetime")


def holds(tree, answers):
    """Whether the tree is met, which no tree always is. `answers` is what `asked` returns: `{key: value}` of what was
    answered."""
    if not tree:
        return True
    [(name, inner)] = tree.items()
    match name:
        case "not":
            return not holds(inner, answers)
        case "and":
            return all(holds(child, answers) for child in inner)
        case "or":
            return any(holds(child, answers) for child in inner)
    return _is_met(name, inner, answers)


def _is_met(name, raw, answers):
    operand, _, lookup = name.rpartition("__")
    value = answers.get(operand)
    if lookup == "isnull":
        return (value is None) is raw
    if isinstance(raw, bool):
        return (value is True) is raw
    if value is None:
        return False
    match lookup:
        case "in":
            return not value.isdisjoint(listed(raw))
        case "icontains":
            return raw.lower() in value.lower()
        case "relative":
            first, last = (day and day.isoformat() for day in dynamic.days(raw))
        case "range":
            first, last = (_like(value, part) for part in listed(raw))
        case _:
            return _COMPARED[lookup](value, _like(value, raw))
    return (first is None or first <= value) and (last is None or value <= last)


def _like(value, raw):
    """What an answer is compared with. Days are text, which has their order."""
    return Decimal(raw) if isinstance(value, Decimal) else raw.strip()


def asked(form, given, known=None):
    """`(questions, answers)`: the questions of the form that apply to these answers, `{field_id: raw}`, and what they
    say in the shape that `holds` compares. A question looks back only, so one that depends on a hidden one finds
    no answer. `known` is what `of_requester` returns."""
    questions, answers = [], dict(known or {})
    for section in form["sections"]:
        if not holds(section.get("only_when"), answers):
            continue
        for question in section["questions"]:
            if holds(question.get("only_when"), answers):
                questions.append(question)
                if (value := _answered(question, given.get(question["field_id"]))) is not None:
                    answers[question["key"]] = value
    return questions, answers


def _answered(question, raw):
    """None for an answer that does not fit its question too: whoever reads the answers refuses it."""
    kind, options = question["type"], {option["id"]: option["key"] for option in question["options"]}
    try:
        value = fields.clean(kind, raw, list(options), question.get("config"))
    except fields.Bad:
        return None
    match value:
        case None | False:
            return None
        case datetime():
            return timezone.localdate(value, dynamic.zone()).isoformat()
        case date():
            return value.isoformat()
        case bool() | Decimal():
            return value
    if "in" in LOOKUPS[kind] or kind in ("file", "files"):
        return {options.get(str(one), str(one)) for one in (value if isinstance(value, list) else [value])}
    return value.strip() or None


def of_requester(user_id):
    """What the form does not ask, in the shape of an answer."""
    departments = {str(id) for id in DepartmentMember.objects.filter(user=user_id).values_list("department", flat=True)}
    return {DEPARTMENT: departments} if departments else {}


def calendar():
    """What a browser needs to know for a relative day, such as "in the last 7 days"."""
    settings = OrgSettings.get()
    return {
        "today": timezone.localdate(timezone=dynamic.zone()),
        "timezone": settings.timezone,
        "week_starts": settings.week_starts,
    }


def for_browser(tree, questions, known, departments):
    """The tree for the person who fills in the form. What is asked about the requester is worked out here, to a group
    without conditions that is met (`and`) or not (`or`), and no department is named but `departments`, the IDs that
    the person may know: no other one can be their answer."""
    if not tree:
        return None
    [(name, inner)] = tree.items()
    if name in ("and", "or"):
        return {name: [for_browser(child, questions, known, departments) for child in inner]}
    if name == "not":
        return {name: for_browser(inner, questions, known, departments)}
    operand, _, lookup = name.rpartition("__")
    if operand in KNOWN:
        return {"and": []} if holds(tree, known) else {"or": []}
    if lookup == "in" and any(one["key"] == operand and one["type"] == "department" for one in questions):
        return {name: ",".join(id for id in listed(inner) if id in departments)}
    return tree


def why(tree, answers, outcome=False):
    """What decides that the tree is not met, as a list of single conditions that all hold now, some of them in
    a `not`."""
    [(name, inner)] = tree.items()
    if name == "not":
        return why(inner, answers, not outcome)
    if name not in ("and", "or"):
        operand, _, lookup = name.rpartition("__")
        if operand not in answers and lookup != "isnull" and not isinstance(inner, bool):
            return [{f"{operand}__isnull": True}]
        return [tree if outcome else {"not": tree}]
    deciding = [child for child in inner if holds(child, answers) is outcome]
    # One is enough to break an "and" and to meet an "or".
    if (name == "and") is not outcome:
        deciding = deciding[:1]
    found = [reason for child in deciding for reason in why(child, answers, outcome)]
    return [reason for place, reason in enumerate(found) if reason not in found[:place]]


def leaves(tree):
    """`(key, lookup, raw)` of every condition."""
    for name, inner in (tree or {}).items():
        if name in ("and", "or"):
            for child in inner:
                yield from leaves(child)
        elif name == "not":
            yield from leaves(inner)
        else:
            operand, _, lookup = name.rpartition("__")
            yield operand, lookup, inner


def is_sound(tree):
    """Whether it can be kept in a draft. What it asks about is looked at when the draft is published, because
    a question can go, move and change while a person writes."""
    return _is_sound(tree) and sum(1 for _ in leaves(tree)) <= MOST_CONDITIONS


def _is_sound(tree, depth=1, negated=False):
    if not isinstance(tree, dict) or len(tree) != 1:
        return False
    [(name, inner)] = tree.items()
    if name == "not":
        return not negated and _is_sound(inner, depth, negated=True)
    if name in ("and", "or"):
        is_list = isinstance(inner, list) and 0 < len(inner) <= MOST_CONDITIONS
        return is_list and depth <= MOST_DEPTH and all(_is_sound(child, depth + 1) for child in inner)
    operand, _, lookup = name.rpartition("__")
    return bool(operand and lookup) and isinstance(inner, (str, bool)) and len(str(inner)) <= LONGEST_VALUE


def problems(draft):
    """What keeps the conditions of a draft from being published: a code, the `key` of the section, question or step
    that has the condition, none for the whole chain, and the `operand` that it asks about."""
    everything = {
        question["key"]: question for section in draft["form"]["sections"] for question in section["questions"]
    }
    earlier = {}
    for section in draft["form"]["sections"]:
        yield from _wrong(section, earlier, everything)
        for question in section["questions"]:
            yield from _wrong(question, earlier, everything)
            earlier[question["key"]] = question
    if steps := draft["chain"]["steps"]:
        for row in ({"only_when": draft["chain"].get("only_when")}, *steps):
            yield from _wrong(row, everything, everything)


def _wrong(row, earlier, everything):
    seen = set()
    for operand, lookup, raw in leaves(row.get("only_when")):
        question = KNOWN.get(operand) or earlier.get(operand)
        if question and _fits(question, lookup, raw):
            continue
        code = "operand_type_changed" if question else "operand_later" if operand in everything else "operand_gone"
        if (code, operand) not in seen:
            seen.add((code, operand))
            yield {"code": code, "operand": operand} | ({"key": row["key"]} if "key" in row else {})


def _fits(question, lookup, raw):
    """Whether the question can still be asked this: it may have another type now, or have lost the option."""
    kind = question["type"]
    if lookup not in LOOKUPS.get(kind, ()) or isinstance(raw, bool) is not (lookup == "isnull" or kind == "checkbox"):
        return False
    if isinstance(raw, bool):
        return True
    if lookup == "in" and kind in ("dropdown", "labels"):
        return {option["key"] for option in question["options"]}.issuperset(listed(raw))
    compared = "number" if kind in _NUMBERS else "date" if kind in _DAYS else "long_text"
    parts = listed(raw) if lookup == "range" else [raw]
    try:
        if lookup == "relative":
            return bool(dynamic.days(raw))
        return len(parts) == (2 if lookup == "range" else 1) and all(
            fields.clean(compared, part) is not None for part in parts
        )
    except ValueError:
        return False
