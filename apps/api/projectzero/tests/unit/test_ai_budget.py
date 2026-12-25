# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.ai import prompts
from projectzero.ai.assistant import sources
from projectzero.ai.budget import INSTRUCTION_TOKENS, answer_tokens, cut, estimate
from projectzero.core.errors import Invalid

pytestmark = [pytest.mark.unit, pytest.mark.feature("ai_connections")]


@pytest.mark.parametrize(
    "text, tokens",
    [
        ("", 0),
        ("abc", 1),
        ("abcd", 2),
        ("Café, 12", 3),
        ("سلام", 2),
        ("سلامة", 3),
        ("طابعة HP", 4),
        ("打印机坏了", 3),
    ],
)
def test_tokens_are_estimated_by_script(text, tokens):
    assert estimate(text) == tokens


def test_the_text_may_fill_two_fifths_and_the_answer_gets_the_rest():
    assert answer_tokens("Fix it.", "a" * 3 * 1638, 4096) == 4096 - 300 - 1638
    with pytest.raises(Invalid) as refusal:
        answer_tokens("Fix it.", "a" * 3 * 1639, 4096)
    assert (refusal.value.code, refusal.value.status) == ("text_too_long", 422)
    assert refusal.value.message_key == "ai.text_too_long"


def test_an_instruction_has_its_own_limit():
    assert answer_tokens("a" * 3 * 300, "Text", 4096)
    with pytest.raises(Invalid) as refusal:
        answer_tokens("a" * 3 * 301, "Text", 4096)
    assert (refusal.value.code, refusal.value.message_key) == ("text_too_long", "ai.instruction_too_long")


@pytest.mark.parametrize("text", ["The printer is broken.", "الطابعة معطلة."])
@pytest.mark.parametrize("action", prompts.ACTIONS)
def test_our_own_instructions_leave_room_for_the_persons(action, text):
    task, _ = prompts.build(action, text, "Make it polite", "ar")
    assert estimate(task) < INSTRUCTION_TOKENS / 2


@pytest.mark.feature("ai_tasks")
@pytest.mark.parametrize(
    "text, tokens, kept",
    [
        ("Order the boxes", 5, "Order the boxes"),
        ("Order the boxes", 4, "Order the"),
        ("Order the boxes", 0, ""),
        ("الطابعة معطلة", 4, "الطابعة"),
        ("x" * 30, 5, "x" * 15),
    ],
)
def test_the_beginning_that_fits(text, tokens, kept):
    assert cut(text, tokens) == kept


# What the AI server is told


@pytest.mark.parametrize(
    "text, words",
    [("The printer is broken.", "Correct the spelling"), ("الطابعة HP معطلة.", "تصحيح الإملاء")],
)
def test_it_is_told_in_the_language_of_the_text(text, words):
    task, sent = prompts.build("fix", text)
    assert words in task and text not in task
    assert sent == text


def test_it_is_told_the_language_to_translate_to():
    assert "to Arabic." in prompts.build("translate", "The printer", target_language="ar")[0]
    assert "إلى الإنجليزية" in prompts.build("translate", "الطابعة", target_language="en")[0]


def test_a_person_gives_their_own_instruction():
    task, sent = prompts.build("custom", "The printer {is} broken.", "Make {it} polite")
    assert task.endswith("Do this with the text: Make {it} polite")
    assert sent == "The printer {is} broken."


def test_without_a_text_the_instruction_is_the_request():
    task, sent = prompts.build("custom", "", "اكتب قائمة")
    assert sent == "اكتب قائمة"
    assert sent not in task and "المطلوب" in task


@pytest.mark.feature("assistant")
@pytest.mark.parametrize("context, lines", [(None, None), (0, None), (2048, 10), (4096, 20), (131072, 20)])
def test_the_short_lines_that_the_model_reads_at_once(context, lines):
    assert sources.fit(context) == lines
