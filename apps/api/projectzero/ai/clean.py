# SPDX-License-Identifier: AGPL-3.0-only

"""Makes plain text of an answer, so that showing it opens nothing from outside."""

import html
import re

import nh3

# Put behind the text. When it disappears, the text ends inside a tag, a comment or a script, and more must come first.
END = "\ue000"

LINE_END = re.compile(r"<br(?:\s[^<>]*)?/?>|</(?:p|div|li|h[1-6])\s*>", re.I)
# People write <sara@example.com>. That looks like a tag and is none.
IN_BRACKETS = re.compile(r"<((?:https?://|[\w.+-]+@)[^\s<>]+)>", re.I)

# An answer can be as long as the text that a person sent, so no expression here reads it again from each place in it.
# A link or image, or what begins like one: there is none in it either, because its line has no "]" or ")" to end one.
LINK = re.compile(r"!?\[[^\]\n]*+(?:\]\(\s*+([^)\n]*+)(\))?)?+")
ADDRESS = re.compile(r"(?:[a-z][a-z0-9+.-]{1,15}://|www\.)[^\s<>()\[\]\"'`|،؛؟«»]*[\w/=&#%+-]", re.I)
# The end of a text, read backwards: a Markdown link that is not finished, and the last word with the links it hangs on
# to. The next piece may go on with them.
UNFINISHED = re.compile(r"(?:(?:[^)\n]*\()?\])?[^\]\n]{0,200}\[|")
LAST = re.compile(r"(?:\)[^)\n]*\(\][^\]\n]*\[|[^\s)]++|\))*+")
# Tags and links inside others are taken out in as many rounds. After these, the signs that make them go too.
MOST_ROUNDS = 20
NO_SIGNS = str.maketrans("", "", "<>[]")


class Cleaner:
    """`feed` each piece, then take the `rest`. `sent` is what the AI server was given: its links may come back."""

    def __init__(self, sent):
        self.sent = sent
        self.held = ""

    def feed(self, piece):
        self.held += piece
        text = _without_html(self.held + END)
        if text.endswith(END):
            text = text.removesuffix(END)
            cut = _cut(text)
            ready = self._clean(text[:cut] + END)
            if ready.endswith(END):
                self.held = text[cut:]
                return ready.removesuffix(END)
        return ""

    def rest(self):
        text, self.held = self.held, ""
        # No tag after all, as in "count<max".
        cut = max(text.rfind(">"), text.rfind("=")) + 1
        return self._clean(text[:cut] + re.sub("<(?=[a-z])", "< ", text[cut:], flags=re.I))

    def _clean(self, text):
        # Taking something out can join what was around it to a new tag or link.
        for _ in range(MOST_ROUNDS):
            if (cleaner := self._without_links(_without_html(text))) == text:
                return text
            text = cleaner
        return self._without_links(text.translate(NO_SIGNS))

    def _without_links(self, text):
        text = LINK.sub(self._without_link, text)
        return ADDRESS.sub(lambda address: address[0] if address[0] in self.sent else "", text)

    def _without_link(self, link):
        target, end = link.groups()
        if not end:
            return link[0]
        name = link[0].partition("](")[0]
        if "![" in name:
            return name.partition("![")[0]
        return link[0] if (target.split() or [""])[0] in self.sent else name[1:]


def from_html(text):
    """The text of what Plane keeps as HTML, such as a description, with one line for each paragraph."""
    plain = html.unescape(nh3.clean(LINE_END.sub("\n", text), tags=set()))
    return "\n".join(filter(None, map(str.strip, plain.split("\n"))))


def _cut(text):
    """Where the part begins that the next piece may go on with."""
    end = text[::-1]
    cut = len(text) - max(LAST.match(end, start).end() for start in (0, UNFINISHED.match(end).end()))
    # A line with a picture waits for its end: a browser fetches a picture without asking.
    picture = text.find("![", text.rfind("\n") + 1)
    return cut if picture < 0 else min(cut, picture)


def _without_html(text):
    """Repeats until nothing changes, because some tags hide others: <textarea><b>."""
    for _ in range(MOST_ROUNDS):
        marked = LINE_END.sub("\n", IN_BRACKETS.sub(r"\1", text))
        # nh3 answers with HTML, where "<" is "&lt;". An entity that the model wrote stays one: it could hide a tag.
        plain = html.unescape(nh3.clean(marked.replace("&", "&amp;"), tags=set()))
        if plain == text:
            return text
        text = plain
    return text.translate(NO_SIGNS)
