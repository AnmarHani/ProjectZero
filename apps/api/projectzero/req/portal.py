# SPDX-License-Identifier: AGPL-3.0-only

"""What a person may ask for, and what they are shown before they send it."""

from functools import reduce
from operator import or_

from django.db.models import Q

from projectzero.core import hooks, i18n
from projectzero.core.permissions import DEPARTMENT
from projectzero.org.access import reach
from projectzero.org.models import Department
from projectzero.req import chain, conditions, readers, types
from projectzero.req.content import files

NAMES = [f"{owner}__name_{locale}" for owner in ("item_type", "department") for locale in i18n.LOCALES]


def open_to(user_id):
    """The request types that the person may send."""
    return _with_names(types.submittable_by(user_id))


def offered_to(user_id):
    """Those and the ones that they may send for somebody else."""
    return _with_names(types.submittable_by(user_id) | types.submittable_by(user_id, for_others=True))


def _with_names(found):
    return found.select_related("item_type__issue_type", "department", "current_version")


def of_department(user_id, department_id):
    """The types of one department that the person may send, for the department's home page."""
    locale = i18n.current_locale()
    return sorted((_named(type, locale) for type in open_to(user_id).filter(department=department_id)), key=_order)


hooks.register("department_asks", of_department)


def types_for(user_id, q=""):
    """By department, each with its types. `q` finds a type by its own name and by that of its department."""
    locale, found = i18n.current_locale(), {}
    whose = _whose(user_id)
    for type in offered_to(user_id).filter(reduce(or_, (Q(**{f"{name}__icontains": q}) for name in NAMES))):
        _, rows = found.setdefault(type.department_id, (type.department, []))
        steps = len(types.definition(type)["chain"]["steps"])
        rows.append({**_named(type, locale), "steps": steps, **whose(type)})
    groups = [
        {"department": _place(place, locale), "types": sorted(rows, key=_order)} for place, rows in found.values()
    ]
    return sorted(groups, key=lambda group: _order(group["department"]))


def known_departments(user_id):
    """The departments that the person may know by name, for an answer that names one: those where they belong or manage
    something, and those they may send a request to."""
    spots = [(DEPARTMENT, id) for id in Department.objects.values_list("id", flat=True)]
    known = {id for _, id in reach.known(reach.reach(user_id), spots)}
    return Department.objects.filter(Q(id__in=known) | Q(id__in=open_to(user_id).values("department")))


hooks.register("known_departments", known_departments)


def _whose(user_id):
    """A function that says for whom the person may send a type."""
    found = (types.submittable_by(user_id, for_others) for for_others in (False, True))
    own, others = (set(each.values_list("id", flat=True)) for each in found)
    return lambda type: {"for_you": type.id in own, "for_others": type.id in others}


def describe(type, user_id, requester_id=None):
    """The form as it is published now, for the person who will fill it in, and who will read what is written in it.
    What it asks and who approves can depend on whom the request is for."""
    locale, version = i18n.current_locale(), type.current_version
    known = conditions.of_requester(requester_id or user_id)
    for_whom = [{"kind": "requester", "items": readers.by_name([requester_id])}] if requester_id else []
    return {
        **_named(type, locale),
        **_whose(user_id)(type),
        "department": _place(type.department, locale),
        "version": version.number,
        "form": form(version.definition, locale, user_id, known),
        "steps": steps(version.definition, type.department, user_id, known),
        "file_limits": files.limits(),
        "readers": {"groups": for_whom + readers.for_type(type), "admins_can_read": type.admins_can_read},
        "help_links": [
            {"title": i18n.name(link["title_en"], link["title_ar"], locale), "url": link["url"]}
            for link in types.help_links(type)
        ],
    }


def _only_when(definition, user_id, known):
    """A function that gives the condition of a section, a question or a step, for whoever fills in the form."""
    questions, departments = types.questions_of(definition), set()
    if any(question["type"] == "department" for question in questions):
        departments = {str(id) for id in known_departments(user_id).values_list("id", flat=True)}

    def of(*rows):
        trees = [row["only_when"] for row in rows if row.get("only_when")]
        told = [conditions.for_browser(tree, questions, known, departments) for tree in trees]
        return {"only_when": told[0] if len(told) == 1 else {"and": told}} if told else {}

    return of


def steps(definition, department, user_id, known):
    """The approval steps before a request is sent, each with what it depends on."""
    only_when, written = _only_when(definition, user_id, known), definition["chain"]
    return [
        step | only_when(written, one)
        for step, one in zip(chain.as_written(written["steps"], department), written["steps"])
    ]


def form(definition, locale, user_id, known):
    """The form of a version, with every text as a name. `known` is what the conditions know of the requester."""
    only_when = _only_when(definition, user_id, known)

    def name(texts):
        return i18n.name(texts["en"], texts["ar"], locale)

    return {
        "calendar": conditions.calendar(),
        "sections": [
            {
                "key": section["key"],
                "title": name(section["title"]),
                **only_when(section),
                "questions": [
                    {
                        **{key: question[key] for key in ("key", "field_id", "type", "required")},
                        "label": name(question["label"]),
                        "help": name(question["help"]),
                        "options": [
                            {"key": each["key"], "id": each["id"], "label": name(each["label"])}
                            for each in question["options"]
                        ],
                        "config": question.get("config") or {},
                        **only_when(question),
                    }
                    for question in section["questions"]
                ],
            }
            for section in definition["form"]["sections"]
        ],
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
