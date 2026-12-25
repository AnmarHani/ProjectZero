# SPDX-License-Identifier: AGPL-3.0-only

"""Departments that the setup guide offers, each with request types that work as they are."""

import json
import re
from functools import reduce
from operator import or_
from pathlib import Path

from django.db.models import Q

from projectzero.core import i18n
from projectzero.core.errors import Conflict
from projectzero.core.permissions import DEPARTMENT
from projectzero.org import audience, departments, grants, roles
from projectzero.org.models import Department
from projectzero.req import types

READY = {
    row["key"]: row
    for row in json.loads(Path(__file__).with_suffix("").joinpath("departments.json").read_text(encoding="utf-8"))
}
ARABIC = re.compile(r"[؀-ۿ]")


def shown():
    locale, codes = i18n.current_locale(), set(Department.objects.values_list("code", flat=True))
    return [
        {
            "key": key,
            "name": row["name"][locale],
            "types": [type["name"][locale] for type in row["types"]],
            "is_there": row["code"] in codes,
        }
        for key, row in READY.items()
    ]


def create(ch, manager, *, key="", name="", with_types):
    """A ready department, or an empty one with a name of its own. The manager resolves its requests."""
    row = READY.get(key) or {"name": {"en": "", "ar": name} if ARABIC.search(name) else {"en": name, "ar": ""}}
    names = {f"name_{locale}": text for locale, text in row["name"].items()}
    same = reduce(or_, (Q(**{column: text}) for column, text in names.items() if text))
    if there := Department.objects.filter(same).first():
        name = i18n.label(there.name_en, there.name_ar, i18n.current_locale())
        raise Conflict("department_exists", {"name": name}, message_key="setup.department_exists")
    department = departments.create(ch, code=row.get("code") or _free_code(name), **names)
    grants.grant(ch, roles.builtin("manager"), audience.make([_person(manager)]), {DEPARTMENT: department.id})
    departments.add_member(ch, department, manager)
    for type in row.get("types", ()) if with_types else ():
        _publish(ch, department, type, row["color"])
    return department


def _publish(ch, department, ready, color):
    icon = {"in_use": "icon", "icon": {"name": ready["icon"], "color": color}}
    type = types.create(ch, department, ready["name"], icon)
    questions = [
        {
            "key": f"q{number}",
            "field_id": None,
            "help": {"en": "", "ar": ""},
            **question,
            "options": [
                {"key": f"q{number}o{at}", "id": None, "label": label}
                for at, label in enumerate(question.get("options", ()))
            ],
        }
        for number, question in enumerate(ready["questions"])
    ]
    section = {"key": "main", "title": {"en": "", "ar": ""}, "questions": questions}
    types.save_draft(ch, type, {"form": {"sections": [section]}, "chain": {"steps": []}})
    everyone = audience.make([{"kind": "everyone"}])
    grants.give(ch, roles.builtin("requester"), everyone, {"type": type.id})
    types.publish(ch, type)


def _person(user):
    return {"kind": "person", "id": str(user.id)}


def _free_code(name):
    """The first letters of the name, as in "RD" for "Research and development". Arabic has none that fit a code."""
    words = re.findall(r"[A-Z0-9]+", name.upper())
    letters = "".join(word[0] for word in words) if len(words) > 1 else "".join(words)
    start = letters[:6] if len(letters) > 1 else f"{letters or 'D'}D"
    taken = set(Department.objects.values_list("code", flat=True))
    return next(code for code in (start, *(f"{start[:4]}{n}" for n in range(2, 100))) if code not in taken)
