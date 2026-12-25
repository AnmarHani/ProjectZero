# SPDX-License-Identifier: AGPL-3.0-only

"""Finds the state of a project that a word names."""

import re
from typing import NamedTuple

from projectzero.ai.spelling import same_spelling
from projectzero.core import i18n
from plane.db.models import StateGroup


class Group(NamedTuple):
    # What Plane calls its standard state, which is the key of its name in `locale/*/states.json`.
    name: str
    words: frozenset


def _form(word):
    return same_spelling(re.sub("[-_]", " ", word))


def _group(name, *words):
    return Group(name, frozenset(map(_form, (name, i18n.t(f"states.{name}", "ar"), *words))))


# Every group a state can be in, in the order of the work. The assistant knows no other list of them.
GROUPS = {
    StateGroup.BACKLOG: _group("Backlog"),
    StateGroup.UNSTARTED: _group("Todo", "to do", "open", "unstarted", "not started", "مفتوح", "لم يبدأ"),
    StateGroup.STARTED: _group(
        *("In Progress", "started", "on progress", "doing", "working on"),
        *("جاري", "جارٍ", "جاري التنفيذ", "جاري العمل", "قيد العمل"),
    ),
    "blocked": _group("Blocked"),
    StateGroup.COMPLETED: _group(
        *("Done", "complete", "completed", "finished", "closed"),
        *("مكتملة", "تم", "منتهي", "منتهية", "منتهٍ"),
    ),
    StateGroup.CANCELLED: _group("Cancelled", "canceled", "ملغاة"),
}


def group(word):
    """The group that a word names by itself, without a project, or None."""
    return next((key for key, known in GROUPS.items() if _form(word) in known.words), None)


def match(word, states):
    """`(state, None)` or `(None, "no_such_status")`.

    `states` are those of one project in their order, as dictionaries with `id`, `name`, `group`, `default` and, when
    there is one, `name_ar` (`items/second_names.py`). The name of a state wins over the words for a group.
    """
    asked = _form(word)
    if named := next((state for state in states if asked in _names(state)), None):
        return named, None
    meant = group(word)
    there = [state for state in states if state["group"] == meant]
    if not there:
        return None, "no_such_status"
    return next((state for state in there if state["default"]), there[0]), None


def _names(state):
    """The stored one and the one that Arabic readers see."""
    return {_form(state["name"]), _form(i18n.state_name(state["name"], state.get("name_ar"), "ar"))}
