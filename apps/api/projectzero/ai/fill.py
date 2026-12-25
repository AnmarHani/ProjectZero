# SPDX-License-Identifier: AGPL-3.0-only

"""Fills in the other language of a form: each text that has one side only gets the other.

The form's texts go to the AI server as numbered lines, each with a word of context, and come back as numbered lines.
Code checks every line that comes back; one that fails is left out and named in `done`. Nothing is stored: the form
shows what came back, and only its Save keeps anything.
"""

import re
from contextlib import aclosing
from dataclasses import dataclass

from asgiref.sync import sync_to_async

from projectzero.ai import budget, client, config, limits, prompts, sse
from projectzero.ai.clean import Cleaner
from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid

# A part may use this share of the context, so that the answer, which can be twice as long, still fits.
PART_SHARE = 0.25
# What a line of the form may be. The words around it are in `prompts.FILL_ABOUT`.
ABOUT = tuple(prompts.FILL_ABOUT["en"])
# So many calls count as one run of the hour, and more than so many are too much for one form.
PARTS_OF_A_RUN = 10
MOST_PARTS = 40
# Line breaks go as this sign, because each line of the answer is one text.
BREAK = "¶"
NUMBERED = re.compile(r"^\s*(\d{1,4})\s*[.):\-]\s*(.*)$")
# An answer that still holds a tag, a link or an entity of its own is not used.
TAG = re.compile(r"<\s*+/?\s*[a-z!]|&[#a-z0-9]+;", re.I)


@dataclass(frozen=True)
class Line:
    n: int
    text: str
    about: str
    to: str
    max: int
    context: str = ""


def run(user, lines):
    """The events of the answer, for `sse.response`. What cannot be answered is refused here with an PzError."""
    settings = config.for_capability("text")
    if not settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    lines = [Line(**line) for line in lines]
    parts, too_long = split(lines, settings["context_tokens"])
    if len(parts) > MOST_PARTS:
        raise Invalid("text_too_long", message_key="ai.fill_too_long")
    for _ in range(0, max(len(parts), 1), PARTS_OF_A_RUN):
        limits.check_hourly(user.id)
    return _events(user, parts, too_long, settings)


def split(lines, context_tokens):
    """(parts, numbers of lines too long for any part). A part holds lines of one direction, in their order."""
    room = int(context_tokens * PART_SHARE)
    parts, too_long = [], []
    for to in ("ar", "en"):
        part, used = [], 0
        for line in (line for line in lines if line.to == to):
            size = budget.estimate(_given(line))
            if size > room:
                too_long.append(line.n)
                continue
            if part and used + size > room:
                parts.append(part)
                part, used = [], 0
            part.append(line)
            used += size
        if part:
            parts.append(part)
    return parts, too_long


def read(answer, part):
    """{number: text} of the lines of `answer` that pass every check. The first good answer for a number counts."""
    asked = {line.n: line for line in part}
    found = {}
    for row in answer.splitlines():
        if (match := NUMBERED.match(row)) and (n := int(match[1])) in asked and n not in found:
            if (text := check(match[2], asked[n])) is not None:
                found[n] = text
    return found


def check(text, line):
    """The text of one answer line, or None when it cannot be used."""
    text = text.strip().replace(BREAK, "\n")
    text = "\n".join(line.strip(" \t") for line in text.split("\n")).strip()
    if not text or len(text) > line.max or TAG.search(text):
        return None
    # The cleaner takes out tags and every link that was not in the form already.
    return text if _cleaned(text, line.text) == text else None


def _cleaned(text, sent):
    cleaner = Cleaner(sent)
    return (cleaner.feed(text) + cleaner.rest()).strip()


def _given(line):
    about = prompts.FILL_ABOUT[prompts.source_of(line.to)][line.about]
    if line.context and line.about in ("help", "option"):
        # Keep the context on the same numbered line, inside the annotation.
        context = " ".join(line.context.split()).replace("(", "（").replace(")", "）")
        about = f"{about}: {context}"
    return f"{line.n}. ({about}) {_one_line(line.text)}"


def _one_line(text):
    return f" {BREAK} ".join(filter(None, map(str.strip, text.split("\n"))))


async def _events(user, parts, failed, settings):
    async with aclosing(limits.wait_for_place(user.id, settings["parallel"])) as line:
        async for place in line:
            yield sse.event("waiting", {"position": place})

    error = None
    async with limits.held(user.id):
        for part in parts:
            got, error = set(), None
            async for event in _part(part, got, settings):
                if isinstance(event, client.AiError):
                    error = event.code
                else:
                    yield event
            failed += [line.n for line in part if line.n not in got]
            if error:
                failed += [line.n for later in parts[parts.index(part) + 1 :] for line in later]
                break
    if error:
        message = i18n.t(f"ai.fill_{error}", await sync_to_async(i18n.locale_of)(user))
        yield sse.event("error", {"code": error, "message": message, "failed": sorted(failed)})
    else:
        yield sse.event("done", {"failed": sorted(failed)})


async def _part(part, got, settings):
    """The `line` events of one part, each as soon as its line is complete, then an AiError if the server failed."""
    messages = prompts.with_extra_instructions(
        prompts.fill(part[0].to, [_given(line) for line in part]),
        "text",
        settings.get("extra_instructions", ""),
        prompts.source_of(part[0].to),
    )
    used = budget.estimate(messages[0]["content"]) + budget.estimate(messages[1]["content"])
    max_tokens = max(settings["context_tokens"] - used, 1)
    held = ""

    def ready(rows):
        for n, text in read(rows, [line for line in part if line.n not in got]).items():
            got.add(n)
            yield sse.event("line", {"n": n, "text": text})

    async with aclosing(
        client.stream(messages, max_tokens=max_tokens, extra=client.NO_THINKING, settings=settings)
    ) as answer:
        try:
            async for piece in answer:
                held += piece
                rows, _, held = held.rpartition("\n")
                for event in ready(rows):
                    yield event
        except client.AiError as failed:
            # A line that was cut off could be half a text, so only whole lines count.
            yield failed
            return
    for event in ready(held):
        yield event
