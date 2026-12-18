# SPDX-License-Identifier: AGPL-3.0-only

"""What a person may ask for, and what they are shown before they send it (FR-11.1, FR-11.7, FR-12.4)."""

from functools import reduce
from operator import or_

from django.db.models import Q

from orgdesk.core import hooks, i18n
from orgdesk.req import chain, readers, types

NAMES = [f"{owner}__name_{locale}" for owner in ("item_type", "department") for locale in i18n.LOCALES]


def open_to(user_id):
    """The request types that the person may send."""
    return types.submittable_by(user_id).select_related("item_type__issue_type", "department", "current_version")


def of_department(user_id, department_id):
    """The types of one department that the person may send, for the department's home page (FR-39.6)."""
    locale = i18n.current_locale()
    return sorted((_named(type, locale) for type in open_to(user_id).filter(department=department_id)), key=_order)


hooks.register("department_asks", of_department)


def types_for(user_id, q=""):
    """By department, each with its types. `q` finds a type by its own name and by that of its department."""
    locale, found = i18n.current_locale(), {}
    for type in open_to(user_id).filter(reduce(or_, (Q(**{f"{name}__icontains": q}) for name in NAMES))):
        _, rows = found.setdefault(type.department_id, (type.department, []))
        rows.append({**_named(type, locale), "steps": len(types.definition(type)["chain"]["steps"])})
    groups = [
        {"department": _place(place, locale), "types": sorted(rows, key=_order)} for place, rows in found.values()
    ]
    return sorted(groups, key=lambda group: _order(group["department"]))


def describe(type):
    """The form as it is published now, and who will read what is written in it."""
    locale, version = i18n.current_locale(), type.current_version
    return {
        **_named(type, locale),
        "department": _place(type.department, locale),
        "version": version.number,
        "form": form(version.definition, locale),
        "steps": chain.as_written(version.definition["chain"]["steps"], type.department),
        "readers": {"groups": readers.for_type(type), "admins_can_read": type.admins_can_read},
        "help_links": [],
    }


def form(definition, locale):
    """The form of a version, with every text as a name."""

    def name(texts):
        return i18n.name(texts["en"], texts["ar"], locale)

    return {
        "sections": [
            {
                "key": section["key"],
                "title": name(section["title"]),
                "questions": [
                    {
                        **{key: question[key] for key in ("key", "field_id", "type", "required")},
                        "label": name(question["label"]),
                        "help": name(question["help"]),
                        "options": [{"id": each["id"], "label": name(each["label"])} for each in question["options"]],
                    }
                    for question in section["questions"]
                ],
            }
            for section in definition["form"]["sections"]
        ]
    }


def _named(type, locale):
    item_type = type.item_type
    return {
        "id": type.id,
        "name": i18n.name(item_type.name_en, item_type.name_ar, locale),
        "icon": item_type.issue_type.logo_props,
    }


def _place(department, locale):
    name = i18n.name(department.name_en, department.name_ar, locale)
    return {"id": department.id, "code": department.code, "name": name}


def _order(row):
    return row["name"]["label"].lower(), str(row["id"])
