# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.ai import states
from projectzero.core.i18n import catalogue
from projectzero.items.status_models import GROUPS
from plane.db.models import DEFAULT_STATES, StateGroup

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]


def state(name, group, default=False, **more):
    return {"id": name, "name": name, "group": group, "default": default, **more}


STANDARD = [state(each["name"], each["group"], each.get("default", False)) for each in DEFAULT_STATES[:5]]
OWN = [
    state("Ideas", "backlog"),
    state("Planned", "unstarted", default=True),
    state("Review", "started"),
    state("Building", "started"),
    state("Shipped", "completed", name_ar="تم الشحن"),
    state("Paid", "completed"),
    # A name that is the word for another group.
    state("Closed", "cancelled"),
]
WORDS = {
    "Backlog": ["backlog", "Backlog", "الأعمال المتراكمة", "الاعمال المتراكمه"],
    "Todo": ["todo", "TODO", "to do", "to-do", "open", "unstarted", "للتنفيذ", "لم يبدأ"],
    "In Progress": [
        *("started", "in progress", "in-progress", "in_progress", "on progress", "On  Progress", "doing", "working on"),
        *("قيد التنفيذ", "قَيْدَ التنفيذ", "جاري", "جارٍ"),
    ],
    "Done": ["done", "complete", "completed", "finished", "closed", "مكتمل", "تم", "منتهي"],
    "Cancelled": ["cancelled", "canceled", "ملغى", "ملغي"],
}


def found(word, among):
    each, code = states.match(word, among)
    return each["name"] if each else code


@pytest.mark.parametrize("name, word", [(name, word) for name, words in WORDS.items() for word in words])
def test_the_words_for_a_group(name, word):
    assert found(word, STANDARD) == name


@pytest.mark.parametrize(
    "word, name",
    [
        ("review", "Review"),
        ("shipped", "Shipped"),
        ("تم الشحن", "Shipped"),
        # Two states in the group and none is the default: the first.
        ("in progress", "Review"),
        ("done", "Shipped"),
        ("مكتمل", "Shipped"),
        ("todo", "Planned"),
        ("closed", "Closed"),
        ("cancelled", "Closed"),
    ],
)
def test_a_project_with_states_of_its_own(word, name):
    assert found(word, OWN) == name


def test_the_default_state_of_the_project_wins_in_its_group():
    among = [*OWN[:3], state("Building", "started", default=True), *OWN[4:]]
    assert found("in progress", among) == "Building"
    assert found("review", among) == "Review"
    assert found("done", among) == "Shipped", "the default lies in another group"


@pytest.mark.feature("arabic")
def test_a_standard_state_is_found_by_the_name_that_arabic_readers_see():
    among = [state("Started", "started"), state("In Progress", "started")]
    assert found("قيد التنفيذ", among) == "In Progress"
    among[1]["name_ar"] = "في العمل"
    assert found("في العمل", among) == "In Progress"


@pytest.mark.parametrize("word", ["", "later", "done?", "almost done", "blocked", "triage", "لاحقًا"])
def test_what_fits_nothing(word):
    assert states.match(word, STANDARD) == (None, "no_such_status")


def test_a_group_without_a_state():
    assert states.match("backlog", OWN[1:]) == (None, "no_such_status")
    assert states.match("backlog", []) == (None, "no_such_status")


def test_every_group_of_plane_is_in_the_one_list():
    """Its states, not those of the intake. A new group needs words here and a name in both languages."""
    assert tuple(states.GROUPS) == GROUPS
    assert [key for key in states.GROUPS if key != "blocked"] == [g for g in StateGroup if g != StateGroup.TRIAGE]
    assert found("متوقف", [state("Paused", "blocked")]) == "Paused"
    assert {group.name for group in states.GROUPS.values()} <= catalogue("ar", "states").keys()
