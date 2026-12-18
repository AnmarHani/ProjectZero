# SPDX-License-Identifier: AGPL-3.0-only

"""Cuts what a person typed into words, numbers, texts, references and signs.

What a phone or an Arabic keyboard puts in is read as well: Arabic digits and the Arabic decimal sign, the Arabic
comma between values, curly quotes, the signs × ÷ − ≤ ≥ ≠, and the invisible marks that set the direction of text.
"""

from dataclasses import dataclass

from orgdesk.items.formula.problems import MAX_LENGTH, stop

NUMBER = "number"
TEXT = "text"
WORD = "word"
REF = "ref"
SIGN = "sign"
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


def _is_word_start(char):
    return ("a" <= char.lower() <= "z") or char == "_"


def read(source, dialect="field"):
    """Every token of `source`, ending with one of kind `END`."""
    if len(source) > MAX_LENGTH:
        stop("too_long", MAX_LENGTH, len(source), limit=MAX_LENGTH)
    tokens = []
    at = 0
    while at < len(source):
        char = source[at]
        if char.isspace() or char in _INVISIBLE:
            at += 1
        elif _is_digit(char) or (char in _DECIMAL_SIGNS and at + 1 < len(source) and _is_digit(source[at + 1])):
            token = _number(source, at)
            tokens.append(token)
            at = token.end
        elif char in _QUOTES:
            token = _text(source, at)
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
            # A word in another script outside braces is almost always a field name without them.
            end = at + 1
            while end < len(source) and (source[end].isalnum() or source[end] == "_"):
                end += 1
            stop("name_without_braces", at, end, name=source[at:end])
        else:
            stop("unexpected_character", at, at + 1, character=char)
    tokens.append(Token(END, "", len(source), len(source)))
    return tokens


def _number(source, at):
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
    if end < len(source) and _is_word_start(source[end]):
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
