# SPDX-License-Identifier: AGPL-3.0-only

"""How much may go to the AI server. Its model is unknown, so tokens can only be estimated."""

import math
import re

from projectzero.core.errors import Invalid

INSTRUCTION_TOKENS = 300
TEXT_SHARE = 0.4
SENTENCE_SHARE = 0.3
# Of a plan. What is left over stays free, because the estimate is rough.
PLAN_INSTRUCTION_TOKENS = 350
LINES_SHARE = 0.25
PLAN_SHARE, MOST_PLAN_TOKENS = 0.2, 1500

# Latin letters, and the punctuation, digits and spaces that every language uses.
LATIN = re.compile(r"[\u0000-\u024f\u2000-\u206f]")


def estimate(text):
    """One token per three Latin characters, and one per two characters of Arabic or any other script."""
    latin = len(LATIN.findall(text))
    return math.ceil(latin / 3 + (len(text) - latin) / 2)


def answer_tokens(instruction, text, context_tokens):
    """What is left for the answer. Refuses what does not fit."""
    if estimate(instruction) > INSTRUCTION_TOKENS:
        raise Invalid("text_too_long", message_key="ai.instruction_too_long")
    if estimate(text) > context_tokens * TEXT_SHARE:
        raise Invalid("text_too_long", message_key="ai.text_too_long")
    return context_tokens - INSTRUCTION_TOKENS - estimate(text)


def check_sentence(text, context_tokens):
    """Refuses a sentence for the assistant that does not fit, with both numbers in words of this very text."""
    used, limit = estimate(text), int(context_tokens * SENTENCE_SHARE)
    if used > limit:
        words = len(text.split())
        details = {"used": words, "limit": words * limit // used, "unit": "words"}
        raise Invalid("text_too_long", details, message_key="ai.sentence_too_long")


def plan_tokens(context_tokens):
    """The room for the steps of a plan."""
    return min(int(context_tokens * PLAN_SHARE), MOST_PLAN_TOKENS)


def cut(text, tokens):
    """The beginning of a text that fits, up to the end of a word."""
    whole = text
    while (used := estimate(text)) > tokens:
        text = text[: len(text) * tokens // used]
    return text if text == whole else text.rpartition(" ")[0] or text
