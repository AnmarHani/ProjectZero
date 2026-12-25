# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.ai import names

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]

PEOPLE = [
    {"id": 1, "display_name": "Sara Haddad", "first_name": "Sara", "email": "s.haddad@example.com"},
    {"id": 2, "display_name": "Sam", "first_name": "Samuel", "email": "sam.fox@example.com"},
    {"id": 3, "display_name": "sara.k", "first_name": "Sara", "email": "sara.k@example.com"},
    {"id": 4, "display_name": "هُدى السيد", "first_name": "هُدى", "email": "huda@example.com"},
    {"id": 5, "display_name": "أحمد", "first_name": "", "email": None},
]
LABELS = [
    {"id": 1, "name": "Fair", "name_ar": "المعرض"},
    {"id": 2, "name": "Needs info?", "name_ar": ""},
    {"id": 3, "name": "عاجل", "name_ar": ""},
]


@pytest.mark.parametrize(
    "word, answer",
    [
        ("sam", (2, None)),
        ("Samuel", (2, None)),
        ("SAM.FOX", (2, None)),
        ("sara  haddad", (1, None)),
        ("s.haddad", (1, None)),
        ("sara", (None, "several_found")),
        ("sara.k", (3, None)),
        # A question mark says that the model was not sure. It may still be wrong in no other way.
        ("sam?", (2, "guess")),
        ("sam ?", (2, "guess")),
        ("sara?", (None, "several_found")),
        ("omar?", (None, "nobody_found")),
        # Nothing is guessed from a part of a name, or from an address.
        ("sa", (None, "nobody_found")),
        ("haddad", (None, "nobody_found")),
        ("sam.fox@example.com", (None, "nobody_found")),
        ("", (None, "nobody_found")),
        ("?", (None, "nobody_found")),
        ("هدى", (4, None)),
        ("هُدَى", (4, None)),
        ("هدي السيد", (4, None)),
        ("هدى؟", (4, "guess")),
        ("احمد", (5, None)),
        ("أَحْمَد", (5, None)),
    ],
)
def test_a_person(word, answer):
    assert names.match(word, PEOPLE) == answer


def test_only_the_candidates_count():
    others = [person for person in PEOPLE if person["id"] != 2]
    for word in ("sam", "Samuel", "sam.fox", "sam?"):
        assert names.match(word, others) == (None, "nobody_found")
        assert names.match(word, []) == (None, "nobody_found")


@pytest.mark.feature("arabic")
@pytest.mark.parametrize(
    "word, answer",
    [
        ("fair", (1, None)),
        ("المَعرِض", (1, None)),
        ("fair?", (1, "guess")),
        ("عاجل", (3, None)),
        ("needs info", (None, "nobody_found")),
        ("bug", (None, "nobody_found")),
    ],
)
def test_a_label_by_either_of_its_names(word, answer):
    assert names.match(word, LABELS) == answer


def test_a_name_that_ends_in_a_question_mark_itself():
    assert names.match("needs info?", LABELS)[0] == 2
