# SPDX-License-Identifier: AGPL-3.0-only

"""What a form of Google Forms becomes here, without Google."""

import pytest

from projectzero.forms import definition, from_google, sharing, values

pytestmark = [pytest.mark.unit, pytest.mark.feature("forms")]


def ask(id, title="A question", required=False, **question):
    return {
        "itemId": f"i{id}",
        "title": title,
        "questionItem": {"question": {"questionId": id, "required": required, **question}},
    }


def options(*labels, **more):
    return {"options": [{"value": label} for label in labels], **more}


COLOURS = {"type": "RADIO", "options": [*options("Red", "Blue")["options"], {"isOther": True}]}
BODY = {
    "formId": "f",
    "revisionId": "1",
    "info": {"title": "Winter drinks", "documentTitle": "x", "description": "Two minutes"},
    "settings": {"emailCollectionType": "RESPONDER_INPUT"},
    "items": [
        ask("a", "Name", True, textQuestion={}),
        ask("b", "More", textQuestion={"paragraph": True}),
        ask("c", "Colour", choiceQuestion=COLOURS),
        ask("d", "Fruit", choiceQuestion=options("Fig", "Date", "Plum", type="CHECKBOX")),
        ask("e", "City", choiceQuestion=options("Riyadh", "Jeddah", type="DROP_DOWN")),
        ask("f", "How was it?", scaleQuestion={"low": 0, "high": 10, "lowLabel": "Bad", "highLabel": "Good"}),
        ask("g", "Stars", ratingQuestion={"ratingScaleLevel": 4, "iconType": "STAR"}),
        ask("h", "Day", dateQuestion={"includeYear": True}),
        ask("i", "Moment", dateQuestion={"includeYear": True, "includeTime": True}),
        ask("j", "Clock", timeQuestion={}),
        ask("k", "Paper", fileUploadQuestion={"maxFiles": 3}),
        {"itemId": "s", "title": "Second part", "description": "Nearly done", "pageBreakItem": {}},
        {"itemId": "p", "imageItem": {"image": {}}},
        {
            "itemId": "t",
            "title": "Service",
            "questionGroupItem": {
                "questions": [
                    {"questionId": "t1", "required": True, "rowQuestion": {"title": "Speed"}},
                    {"questionId": "t2", "required": True, "rowQuestion": {"title": "Taste"}},
                ],
                "grid": {"columns": options("Poor", "Good", type="RADIO")},
            },
        },
    ],
}  # fmt: skip


def read(body=BODY):
    return from_google.read(body, title="Untitled", email_title="Email address")


def test_every_kind_of_question():
    ours, lost = read()
    kinds = [(item["title"], item["type"]) for item in ours["items"]]
    assert kinds == [
        ("Email address", "email"), ("Name", "short_text"), ("More", "long_text"), ("Colour", "choice"),
        ("Fruit", "choices"), ("City", "dropdown"), ("How was it?", "scale"), ("Stars", "stars"), ("Day", "date"),
        ("Moment", "short_text"), ("Clock", "time"), ("Paper", "long_text"), ("Second part", "section"),
        ("Service", "table"),
    ]  # fmt: skip
    assert lost == ["pictures", "uploads"]
    by_title = {item["title"]: item for item in ours["items"]}
    assert by_title["Name"]["required"] and by_title["Service"]["required"] and by_title["Colour"]["other"]
    assert (by_title["How was it?"]["low"], by_title["How was it?"]["high_label"]) == (0, "Good")
    assert (ours["title"], ours["description"], ours["language"]) == ("Winter drinks", "Two minutes", "en")
    # It can be published as it is, and the same form gives the same IDs.
    assert definition.problems(ours, sharing.START) == [] and read()[0] == ours


def said(*texts):
    return {"textAnswers": {"answers": [{"value": text} for text in texts]}}


def test_lists_that_are_too_long():
    many = options(*(f"Number {n}" for n in range(definition.MOST_OPTIONS + 1)), type="RADIO")
    ours, lost = read({"info": {"title": "Long"}, "items": [ask("a", "Which?", choiceQuestion=many)]})
    [item] = ours["items"]
    assert (len(item["options"]), item["other"], lost) == (definition.MOST_OPTIONS, True, ["options"])
    last = {"answers": {"a": {"textAnswers": {"answers": [{"value": f"Number {definition.MOST_OPTIONS}"}]}}}}
    assert from_google.answers(last, ours) == {item["id"]: {"other": f"Number {definition.MOST_OPTIONS}"}}


def test_the_answers():
    ours, _ = read()
    response = {
        "respondentEmail": "sara@example.com",
        "answers": {
            "a": said("Sara"), "c": said("Green"), "d": said("Fig", "Plum"), "e": said("Paris"), "f": said("7"),
            "g": said("4"), "h": said("2026-12-01"), "j": said("09:30"), "t1": said("Good"),
            "k": {"fileUploadAnswers": {"answers": [{"fileId": "abc", "fileName": "x.pdf"}]}}, "gone": said("x"),
        },
    }  # fmt: skip
    found = from_google.answers(response, ours)
    kept, wrong = values.read(ours, found, people=None, files=None)
    item = {each["title"]: each for each in ours["items"]}

    def value(title):
        return kept.get(item[title]["id"])

    def option(title, *labels):
        return [each["id"] for each in item[title]["options"] if each["label"] in labels]

    assert value("Email address") == "sara@example.com" and value("Colour") == {"other": "Green"}
    # A city that is no option any more is left out, and so is an answer to a question that is gone.
    assert value("Fruit") == option("Fruit", "Fig", "Plum") and value("City") is None
    assert (value("How was it?"), value("Stars"), value("Day"), value("Clock")) == (7, 4, "2026-12-01", "09:30")
    assert value("Paper") == "https://drive.google.com/open?id=abc"
    # One row of two is no whole answer to a table that needs both, but nothing else is lost by it.
    assert set(wrong) == {item["Service"]["id"]}


def test_a_quiz_keeps_what_is_right():
    grading = {"pointValue": 3, "correctAnswers": {"answers": [{"value": "Mars"}]}}
    body = {
        "info": {"documentTitle": "Planets"},
        "settings": {"quizSettings": {"isQuiz": True}},
        "items": [ask("a", "Red one", choiceQuestion=options("Mars", "Venus", type="RADIO"), grading=grading)],
    }
    ours, _ = read(body)
    [item] = ours["items"]
    assert (ours["title"], ours["quiz"], item["points"]) == ("Planets", "later", 3)
    assert item["right"] == [item["options"][0]["id"]]


@pytest.mark.parametrize(
    "address, wrong",
    [
        ("https://docs.google.com/forms/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123/edit#responses", None),
        ("docs.google.com/a/example.com/forms/u/1/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123", None),
        ("1AbCdEfGhIjKlMnOpQrStUvWxYz0123", None),
        ("https://docs.google.com/forms/d/e/1FAIpQLSdAbCdEfGhIjKlMnOp/viewform", "public_address"),
        ("https://forms.gle/AbCdEf", "public_address"),
        ("https://example.com/forms/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123/edit", "no_address"),
        ("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123/edit", "no_address"),
    ],
)
def test_the_address(address, wrong):
    assert from_google.id_in(address) == (None if wrong else "1AbCdEfGhIjKlMnOpQrStUvWxYz0123", wrong)
