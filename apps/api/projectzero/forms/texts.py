# SPDX-License-Identifier: AGPL-3.0-only

"""An answer as a person reads it: in the table, in a file, in an email and in an automation."""

import re

from projectzero.core import i18n
from projectzero.forms.definition import CHOICES, OTHER, questions
from projectzero.forms.form_models import AnswerFile
from plane.db.models import User

_UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


class Names:
    """What the people and files that these values name are called. Two queries for any number of them."""

    def __init__(self, values):
        ids = {one for value in values for one in _ids(value)}
        self.people = {str(id): name for id, name in _named(User, ids, "display_name")}
        self.files = {str(id): name for id, name in _named(AnswerFile, ids, "name")}


def names_in(answers):
    return Names(value for answer in answers for value in answer.values.values())


def _named(model, ids, column):
    return model.objects.filter(id__in=ids).values_list("id", column) if ids else ()


def _ids(value):
    for one in value if isinstance(value, list) else [value]:
        if isinstance(one, str) and _UUID.fullmatch(one):
            yield one


def option(item, value):
    if isinstance(value, dict):
        return value[OTHER]
    return next((row["label"] for row in item["options"] if row["id"] == value), "")


def shown(item, value, locale, names):
    """One line, or None without an answer."""
    kind = item["type"]
    comma = i18n.t("forms.comma", locale)
    if value is None:
        return None
    if kind == "yes_no":
        return i18n.t("forms.yes" if value else "forms.no", locale)
    if kind == "choices":
        return comma.join(option(item, one) for one in value)
    if kind in CHOICES:
        return option(item, value)
    if kind == "ranking":
        return comma.join(f"{at}. {option(item, one)}" for at, one in enumerate(value, 1))
    if kind == "table":
        return "; ".join(
            f"{row['label']}: {cell(item, value.get(row['id']), comma)}" for row in item["rows"] if row["id"] in value
        )
    if kind == "person":
        return names.people.get(value, i18n.t("forms.somebody", locale))
    if kind == "file":
        return comma.join(names.files.get(one, "") for one in value)
    return str(value)


def cell(item, value, comma):
    """What was chosen in one row of a table."""
    chosen = value if isinstance(value, list) else [value]
    return comma.join(column["label"] for column in item["columns"] if column["id"] in chosen)


def columns(definitions):
    """Every question of these versions once, the ones of the newest first: `[(item, whether it is still asked)]`."""
    found, order = {}, []
    for newest, definition in enumerate(definitions):
        for item in questions(definition):
            if item["id"] not in found:
                found[item["id"]] = item
                order.append((item, newest == 0))
    return order
