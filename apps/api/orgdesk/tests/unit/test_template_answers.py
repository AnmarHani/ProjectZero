# SPDX-License-Identifier: AGPL-3.0-only

"""The answers to a template's variables, cleaned and written into texts (FR-24, design 11.14, "Variables")."""

from datetime import date
from decimal import Decimal

import pytest

from orgdesk.proj.tpl import answers
from orgdesk.proj.tpl.answers import Wrong, clean, filled, shown

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-24")]

PERSON = "0b0f1c4e-5d0a-4a54-8c43-2f7f5a1d9e10"
SIZE = {
    "key": "size",
    "type": "choice",
    "options": [
        {"key": "small", "name": {"en": "Small", "ar": "صغير"}},
        {"key": "large", "name": {"en": "Large", "ar": "كبير"}},
    ],
}


def variable(type_, **more):
    return {"key": "x", "type": type_} | more


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_an_empty_answer_is_none(raw):
    assert clean(variable("text"), raw) is None
    assert clean(variable("date"), raw, typed=True) is None


def test_a_text_is_kept_as_typed_up_to_its_length():
    assert clean(variable("text"), " Maya ") == " Maya "
    assert clean(variable("long_text"), "x" * 5000) == "x" * 5000
    with pytest.raises(Wrong):
        clean(variable("text"), "x" * 256)
    with pytest.raises(Wrong):
        clean(variable("text"), 12)


def test_a_number_reads_arabic_digits_and_a_typed_one_its_thousands():
    assert clean(variable("number"), "12.5") == Decimal("12.5")
    assert clean(variable("number"), 3) == Decimal(3)
    assert clean(variable("number"), "١٢٫٥") == Decimal("12.5")
    assert clean(variable("number"), "1,250", typed=True) == Decimal(1250)
    for wrong in ("1,250", "ten", "NaN", "Infinity", True):
        with pytest.raises(Wrong):
            clean(variable("number"), wrong)


def test_an_amount_is_rounded_to_its_currency():
    assert clean(variable("money", currency="SAR"), "10.005") == Decimal("10.01")
    assert clean(variable("money", currency="JPY"), "10.5") == Decimal(11)
    assert clean(variable("money", currency="KWD"), "1.2345") == Decimal("1.235")


def test_a_date_is_iso_unless_typed():
    assert clean(variable("date"), "2027-01-19") == date(2027, 1, 19)
    assert clean(variable("date"), "٢٠٢٧-٠١-١٩") == date(2027, 1, 19)
    with pytest.raises(Wrong):
        clean(variable("date"), "19/1/2027")
    for typed in ("19/1/2027", "19 Jan 2027", "19 January, 2027", "19 يناير 2027", "١٩ يناير ٢٠٢٧"):
        assert clean(variable("date"), typed, typed=True) == date(2027, 1, 19), typed
    for wrong in ("31/2/2027", "19 Janvier 2027", "tomorrow", "2027-13-01"):
        with pytest.raises(Wrong):
            clean(variable("date"), wrong, typed=True)


def test_yes_or_no_is_a_boolean_or_a_typed_word():
    assert clean(variable("yes_no"), True) is True
    assert clean(variable("yes_no"), False) is False
    assert clean(variable("yes_no"), "Yes", typed=True) is True
    assert clean(variable("yes_no"), "لا", typed=True) is False
    with pytest.raises(Wrong):
        clean(variable("yes_no"), "yes")
    with pytest.raises(Wrong):
        clean(variable("yes_no"), "maybe", typed=True)


def test_a_choice_is_a_key_or_a_typed_name_in_either_language():
    assert clean(SIZE, "small") == "small"
    assert clean(SIZE, "Large", typed=True) == "large"
    assert clean(SIZE, " كبير ", typed=True) == "large"
    with pytest.raises(Wrong):
        clean(SIZE, "Large")
    with pytest.raises(Wrong):
        clean(SIZE, "medium", typed=True)
    priority = variable("choice", options_from="priority")
    assert clean(priority, "urgent") == "urgent"
    with pytest.raises(Wrong):
        clean(priority, "critical")
    # A dropdown field's options are checked against the field when the answer is used.
    assert clean(variable("choice", options_from={"field": PERSON}), "anything") == "anything"


def test_a_person_is_an_id_or_found_by_what_was_typed():
    assert clean(variable("person"), PERSON.upper()) == PERSON
    with pytest.raises(Wrong):
        clean(variable("person"), "Maya")
    people = {"maya@example.com": PERSON}.get
    assert clean(variable("person"), " maya@example.com ", typed=True, people=people) == PERSON
    with pytest.raises(Wrong):
        clean(variable("person"), "Omar", typed=True, people=people)


def test_an_answer_reads_in_the_language_of_whoever_uses_the_template():
    names = {PERSON: "Maya"}.get
    assert shown(variable("number"), Decimal("1250.50"), "en", names) == "1,250.5"
    assert shown(variable("number"), Decimal("-1250"), "en", names) == "-1,250"
    assert shown(variable("money", currency="SAR"), Decimal(1250), "en", names) == "1,250.00 SAR"
    assert shown(variable("date"), date(2027, 1, 19), "en", names) == "19 Jan 2027"
    assert shown(variable("date"), date(2027, 1, 19), "ar", names) == "19 يناير 2027"
    assert shown(variable("yes_no"), True, "en", names) == "Yes"
    assert shown(variable("yes_no"), False, "ar", names) == "لا"
    assert shown(variable("person"), PERSON, "en", names) == "Maya"
    assert shown(SIZE, "large", "ar", names) == "كبير"
    assert shown(SIZE, "large", "en", names) == "Large"
    assert shown(variable("text"), None, "en", names) == ""


def test_a_text_is_filled_once_and_escaped_where_it_is_html():
    values = {"employee": "{{employee}}", "team": "R&D <Ops>"}
    read = lambda inside: values.get(inside, "")  # noqa: E731
    assert filled("Onboard {{ employee }} into {{team}}", read) == "Onboard {{employee}} into R&D <Ops>"
    assert filled("<p>{{team}}</p>", read, html=True) == "<p>R&amp;D &lt;Ops&gt;</p>"
    assert filled("{{nobody}}!", read) == "!"
    assert filled("", read) == "" and filled(None, read) is None


def test_values_go_out_as_json():
    assert answers.as_json(Decimal("10.50")) == "10.50"
    assert answers.as_json(date(2027, 1, 19)) == "2027-01-19"
    assert answers.as_json(True) is True
