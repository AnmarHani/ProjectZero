# SPDX-License-Identifier: AGPL-3.0-only

"""Cuts what a person typed into words, numbers, texts, references and signs.

What a phone or an Arabic keyboard puts in is read as well: Arabic digits and the Arabic decimal sign, the Arabic
comma between values, curly quotes, the signs × ÷ − ≤ ≥ ≠, and the invisible marks that set the direction of text.
"""

import re
import unicodedata
from calendar import monthrange
from dataclasses import dataclass

from projectzero.items.formula.problems import FIELD, LIMITS, TEMPLATE, stop
from projectzero.items.formula.values import FIRST_YEAR, LAST_YEAR

NUMBER = "number"
TEXT = "text"
WORD = "word"
REF = "ref"
SIGN = "sign"
# Only in the template dialect: `{{launch}}`, `{{#3.due}}`, `{{cycle1.end}}`, and a date written out, `2027-03-01`.
TEMPLATE_REF = "template_ref"
DATE = "date"
OPEN = "("
CLOSE = ")"
COMMA = ","
END = "end"

# The longest number that is read; more digits are a mistake, not an amount.
MAX_NUMBER_LENGTH = 30

_DIGITS = {**{chr(0x0660 + n): str(n) for n in range(10)}, **{chr(0x06F0 + n): str(n) for n in range(10)}}
_DECIMAL_SIGNS = {".", "\u066b"}
_QUOTES = {'"', "\u201c", "\u201d", "\u201e"}
_COMMAS = {",", "\u060c"}
_WRITTEN_DATE = r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})(?![\d\w])"
_INVISIBLE = {"\u200e", "\u200f", "\u061c", "\u200b", "\ufeff", "\u2066", "\u2067", "\u2068", "\u2069"}
# Two-character signs first, so that `<=` is not read as `<` then `=`.
_SIGNS = {
    "<=": "<=",
    ">=": ">=",
    "<>": "<>",
    "!=": "<>",
    "==": "=",
    "+": "+",
    "-": "-",
    "\u2212": "-",
    "*": "*",
    "\u00d7": "*",
    "/": "/",
    "\u00f7": "/",
    "&": "&",
    "=": "=",
    "<": "<",
    ">": ">",
    "\u2264": "<=",
    "\u2265": ">=",
    "\u2260": "<>",
}


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    start: int
    end: int


def _is_digit(char):
    return "0" <= char <= "9" or char in _DIGITS


def _is_mark(char):
    """A vowel sign or tanween written over an Arabic letter, as in يومًا."""
    return unicodedata.category(char) == "Mn"


def _is_word_start(char):
    return ("a" <= char.lower() <= "z") or char == "_"


def read(source, dialect=FIELD):
    """Every token of `source`, ending with one of kind `END`."""
    limits = LIMITS[dialect]
    if len(source) > limits.length:
        stop(limits.code("too_long"), limits.length, len(source), limit=limits.length)
    tokens = []
    at = 0
    while at < len(source):
        char = source[at]
        if char.isspace() or char in _INVISIBLE:
            at += 1
        elif dialect == TEMPLATE and _is_digit(char) and (written := _date(source, at)):
            tokens.append(written)
            at = written.end
        elif _is_digit(char) or (char in _DECIMAL_SIGNS and at + 1 < len(source) and _is_digit(source[at + 1])):
            token = _number(source, at, dialect)
            tokens.append(token)
            at = token.end
        elif char in _QUOTES:
            token = _text(source, at)
            tokens.append(token)
            at = token.end
        elif char == "{" and dialect == TEMPLATE:
            token = _template_ref(source, at)
            tokens.append(token)
            at = token.end
        elif char == "{":
            token = _ref(source, at, dialect)
            tokens.append(token)
            at = token.end
        elif char == "}":
            stop("unopened_reference", at, at + 1)
        elif _is_word_start(char):
            end = at + 1
            while end < len(source) and (_is_word_start(source[end]) or "0" <= source[end] <= "9"):
                end += 1
            tokens.append(Token(WORD, source[at:end], at, end))
            at = end
        elif char in (OPEN, CLOSE):
            tokens.append(Token(char, char, at, at + 1))
            at += 1
        elif char in _COMMAS:
            tokens.append(Token(COMMA, ",", at, at + 1))
            at += 1
        elif len(pair := source[at : at + 2]) == 2 and pair in _SIGNS:
            tokens.append(Token(SIGN, _SIGNS[pair], at, at + 2))
            at += 2
        elif char in _SIGNS:
            tokens.append(Token(SIGN, _SIGNS[char], at, at + 1))
            at += 1
        elif char.isalpha():
            end = at + 1
            while end < len(source) and (source[end].isalnum() or source[end] == "_" or _is_mark(source[end])):
                end += 1
            if dialect == TEMPLATE:
                # Arabic units of time, as in `3 أيام عمل`. The parser says what any other word is.
                tokens.append(Token(WORD, source[at:end], at, end))
                at = end
                continue
            # A word in another script outside braces is almost always a field name without them.
            stop("name_without_braces", at, end, name=source[at:end])
        else:
            stop("unexpected_character", at, at + 1, character=char)
    tokens.append(Token(END, "", len(source), len(source)))
    return tokens


def _number(source, at, dialect=FIELD):
    end = at
    digits = []
    seen_point = False
    while end < len(source):
        char = source[end]
        if _is_digit(char):
            digits.append(_DIGITS.get(char, char))
        elif char in _DECIMAL_SIGNS and not seen_point and end + 1 < len(source) and _is_digit(source[end + 1]):
            seen_point = True
            digits.append(".")
        else:
            break
        end += 1
    if end - at > MAX_NUMBER_LENGTH:
        stop("number_too_long", at, end, limit=MAX_NUMBER_LENGTH)
    if end < len(source) and _is_word_start(source[end]) and dialect != TEMPLATE:
        # In a template, `10d` and `3wd` are lengths of time, which the parser reads.
        stop("number_then_word", at, end + 1)
    return Token(NUMBER, "".join(digits), at, end)


def _text(source, at):
    """A text in quotes. A straight quote inside it is written twice, as in a spreadsheet."""
    end = at + 1
    chars = []
    while end < len(source):
        char = source[end]
        if char == '"' and source[end + 1 : end + 2] == '"':
            chars.append('"')
            end += 2
        elif char in _QUOTES:
            return Token(TEXT, "".join(chars), at, end + 1)
        else:
            chars.append(char)
            end += 1
    stop("unclosed_text", at, len(source))


def _ref(source, at, dialect):
    """A field or a built-in in braces: `{Budget}`. In a field formula `{{` is a mistake."""
    if source[at + 1 : at + 2] == "{" and dialect == "field":
        stop("double_brace", at, at + 2)
    end = source.find("}", at + 1)
    newline = source.find("\n", at + 1)
    if end < 0 or 0 <= newline < end:
        stop("unclosed_reference", at, len(source) if end < 0 else newline)
    name = " ".join("".join(char for char in source[at + 1 : end] if char not in _INVISIBLE).split())
    if "{" in name:
        stop("unclosed_reference", at, at + 1 + source[at + 1 : end].index("{"))
    if not name:
        stop("empty_reference", at, end + 1)
    return Token(REF, name, at, end + 1)


def _date(source, at):
    """A date written out, `2027-03-01`, or None when the digits are not one."""
    found = re.match(_WRITTEN_DATE, "".join(_DIGITS.get(char, char) for char in source[at : at + 12]))
    if not found:
        return None
    year, month, day = (int(part) for part in found.groups())
    end = at + found.end()
    typed = source[at:end]
    if not 1 <= month <= 12:
        stop("no_such_month", at, end, date=typed)
    if not 1 <= day <= monthrange(year, month)[1]:
        stop("no_such_day", at, end, date=typed)
    if not FIRST_YEAR <= year <= LAST_YEAR:
        stop("rule_outside_years", at, end, year=year)
    return Token(DATE, f"{year:04d}-{month:02d}-{day:02d}", at, end)


def _template_ref(source, at):
    """`{{key}}` in a template rule. A single brace names a field, which a template rule cannot read."""
    if source[at + 1 : at + 2] != "{":
        stop("rule_single_brace", at, at + 1)
    end = source.find("}}", at + 2)
    newline = source.find("\n", at + 2)
    if end < 0 or 0 <= newline < end:
        stop("unclosed_reference", at, len(source) if end < 0 else newline)
    name = "".join(char for char in source[at + 2 : end] if char not in _INVISIBLE).strip()
    if not name:
        stop("empty_reference", at, end + 2)
    return Token(TEMPLATE_REF, name, at, end + 2)
