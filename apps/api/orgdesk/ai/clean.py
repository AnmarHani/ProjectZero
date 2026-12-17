# SPDX-License-Identifier: AGPL-3.0-only

"""Makes plain text of an answer, so that showing it opens nothing from outside."""

import html
import re

import nh3

# Put behind the text. When it disappears, the text ends inside a tag, a comment or a script, and more must come first.
END = "\ue000"

LINE_END = re.compile(r"<br\s*/?>|</(?:p|div|li|h[1-6])\s*>", re.I)
# People write <sara@example.com>. That looks like a tag and is none.
IN_BRACKETS = re.compile(r"<((?:https?://|[\w.+-]+@)[^\s<>]+)>", re.I)

IMAGE = re.compile(r"!\[[^\]\n]*\]\([^)\n]*\)")
LINK = re.compile(r"\[([^\]\n]*)\]\(\s*([^\s)]*)[^)\n]*\)")
ADDRESS = re.compile(r"(?:[a-z][a-z0-9+.-]{1,15}://|www\.)[^\s<>()\[\]\"'`|،؛؟«»]*[\w/=&#%+-]", re.I)
# The last word or Markdown link, with the links it hangs on to. The next piece may go on with it.
UNFINISHED = re.compile(r"(?:[^\s\[]*\[[^\]\n]*\]\([^)\n]*\))*(?:\S*|[^\s\[]*\[[^\]\n]{0,200}(?:\](?:\([^)\n]*)?)?)\Z")
# No tag after all, as in "count<max".
NEVER_CLOSED = re.compile(r"<(?=[a-z][^>=]*\Z)", re.I)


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
            cut = UNFINISHED.search(text).start()
            ready = self._clean(text[:cut] + END)
            if ready.endswith(END):
                self.held = text[cut:]
                return ready.removesuffix(END)
        return ""

    def rest(self):
        text, self.held = NEVER_CLOSED.sub("< ", self.held), ""
        return self._clean(text)

    def _clean(self, text):
        # Taking something out can join what was around it to a new tag or link.
        while (cleaner := self._without_links(_without_html(text))) != text:
            text = cleaner
        return text

    def _without_links(self, text):
        text = IMAGE.sub("", text)
        text = LINK.sub(lambda link: link[0] if link[2] in self.sent else link[1], text)
        return ADDRESS.sub(lambda address: address[0] if address[0] in self.sent else "", text)


def from_html(text):
    """The text of what Plane keeps as HTML, such as a description, with one line for each paragraph."""
    plain = html.unescape(nh3.clean(LINE_END.sub("\n", text), tags=set()))
    return re.sub(r"\s*\n\s*", "\n", plain).strip()


def _without_html(text):
    """Repeats until nothing changes, because some tags hide others: <textarea><b>."""
    while True:
        marked = LINE_END.sub("\n", IN_BRACKETS.sub(r"\1", text))
        # nh3 answers with HTML, where "<" is "&lt;". An entity that the model wrote stays one: it could hide a tag.
        plain = html.unescape(nh3.clean(marked.replace("&", "&amp;"), tags=set()))
        if plain == text:
            return text
        text = plain
