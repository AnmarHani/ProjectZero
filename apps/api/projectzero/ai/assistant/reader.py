# SPDX-License-Identifier: AGPL-3.0-only

"""Reads the steps that the model writes, each as soon as its closing brace has arrived.

The whole need not be valid. A server without a schema wraps it in words, and an answer may end in the middle.
"""

import json
import re

TEXT, NUMBER, TEXTS = "text", "number", "texts"
KEYS = {
    "do": TEXT,
    "why": TEXT,
    "from": NUMBER,
    "title": TEXT,
    "status": TEXT,
    "priority": TEXT,
    "due": TEXT,
    "who": TEXT,
    "labels": TEXTS,
    "start": TEXT,
    "cycle": TEXT,
    "module": TEXT,
    "on": "targets",
    "under": "parent",
    "text": TEXT,
}
FITS = {
    "targets": lambda x: x == "all" or (isinstance(x, list) and all(type(n) is int for n in x)),
    "parent": lambda x: type(x) is int or (isinstance(x, str) and bool(re.fullmatch("s[1-9][0-9]?", x))),
    TEXT: lambda value: isinstance(value, str),
    NUMBER: lambda value: type(value) is int,
    TEXTS: lambda value: isinstance(value, list) and all(isinstance(each, str) for each in value),
}
STEPS_BEGIN = re.compile(r'"steps"\s*:\s*\Z')
STEP_BEGINS = re.compile(r'\{\s*"do"\s*:\Z')


async def steps(stream):
    """`stream` is what `ask.model` yields. This yields `(event, None)` while others are ahead, `(None, step)` for each
    step, and `(None, None)` for one that cannot be read."""
    scanner = _Scanner()
    async for waiting, piece in stream:
        if waiting:
            yield waiting, None
        for char in piece:
            if (text := scanner.take(char)) is not None:
                yield None, _step(text)
    if scanner.is_inside:
        yield None, None


def _step(text):
    """The keys that we know and that say something, or None."""
    try:
        found = json.loads(text, strict=False)
    except (ValueError, RecursionError):
        return None
    return checked(found)


def checked(found):
    if not isinstance(found, dict):
        return None
    step = {key: value for key, value in found.items() if key in KEYS and value not in (None, "", [])}
    if "do" not in step or not all(FITS[KEYS[key]](value) for key, value in step.items()):
        return None
    return step


class _Scanner:
    """Finds the text of each element of the list `steps`, or of each object where there is no such list."""

    def __init__(self):
        self.text = ""
        self.open = []
        # How deep the list `steps` lies, once it has begun.
        self.depth = None
        self.in_string = self.is_escaped = False

    def take(self, char):
        """The text of an element that ends with this character, or None."""
        self.text += char
        if char == ":" and (begun := STEP_BEGINS.search(self.text)) and begun.start():
            # A brace or a quotation mark is missing in the step before. That costs this one step and no other.
            broken, self.text = self.text[: begun.start()], begun[0]
            self.open = [*self.open[: self.depth or 0], "{"]
            self.in_string = self.is_escaped = False
            return broken if '"do"' in broken else None
        if self.in_string:
            self.in_string = char != '"' or self.is_escaped
            self.is_escaped = char == "\\" and not self.is_escaped
        elif char == '"':
            self.in_string = True
        elif char in "{[":
            if char == "[" and self.depth is None and STEPS_BEGIN.search(self.text[:-1]):
                self.depth, self.text = len(self.open) + 1, ""
            elif char == "{" and self._is_between():
                self.text = char
            self.open.append(char)
        elif char == "}" and self.open[-1:] == ["{"]:
            self.open.pop()
            if self._is_between() and self.text.startswith("{"):
                step, self.text = self.text, ""
                # Without the list, words in braces are only words.
                return step if self.depth or '"do"' in step else None
        elif char in ",]" and len(self.open) == self.depth:
            # Whatever is left here is no object.
            rest, self.text = self.text[:-1].strip(), ""
            if char == "]":
                self.open.pop()
                self.depth = None
            return rest or None
        elif char == "]" and self.open[-1:] == ["["]:
            self.open.pop()
        return None

    @property
    def is_inside(self):
        """Whether the answer ended in the middle of a step."""
        return bool(self.text.strip()) if self.depth else '"do"' in self.text

    def _is_between(self):
        return len(self.open) == self.depth if self.depth else self.open in ([], ["["])
