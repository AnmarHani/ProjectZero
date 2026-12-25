# SPDX-License-Identifier: AGPL-3.0-only

"""Summaries of a work item, and of a cycle, a module or a project for a period. Code counts, the model only words it.

Nothing that is sent or received is stored or logged.
"""

from contextlib import aclosing

from projectzero.ai import budget, config, prompts, sse, states
from projectzero.ai.assistant import ask, sight
from projectzero.core import i18n
from projectzero.core.errors import NotFound

# Room for five short sentences.
ANSWER_TOKENS = 300
TITLE_LENGTH = 120


def run(user, what, id, period=None, emit=sse.event):
    """The events `waiting`, `note` and `delta` of a summary, for a kind of the assistant (`assistant/ask.py`), which
    adds `done` and `error`. `what` is `item`, `cycle`, `module` or `project`.

    `period` is the first and the last day. Without it a cycle and a module have their own dates, and a project is
    described only as it is now. What this person cannot open is refused here with a `NotFound`.
    """
    room = int(config.for_capability("text")["context_tokens"] * budget.TEXT_SHARE)
    read = sight.item(user, id) if what == "item" else sight.place(user, what, id, period)
    if not read:
        raise NotFound()
    if what == "item":
        language = prompts.language_of(" ".join([read.title, read.description, *read.comments]))
        text, notes = _written_out(read, language, room)
    else:
        language = i18n.locale_of(user)
        text, notes = _fact_sheet(what, read, language, room)
    messages = prompts.summary("item" if what == "item" else "place", text, language)
    return _events(user, emit, notes, messages)


async def _events(user, emit, notes, messages):
    for code, used, of in notes:
        if used < of:
            yield emit("note", {"code": code, "used": used, "of": of})
    async with aclosing(ask.written(user, emit, messages, max_tokens=ANSWER_TOKENS, capability="text")) as answer:
        async for event in answer:
            yield event


# What the model gets


def _written_out(item, language, room):
    """The text, and (code, used, of) for what may have been cut."""
    label = prompts.LABELS[language]
    head = f"{label['title']}: {item.title}\n{label['description']}: "
    above = f"\n{label['comments']}:\n"
    room -= budget.estimate(head) + budget.estimate(above)
    # A long description leaves half of the room to the comments.
    description = budget.cut(item.description, room // 2 if item.comments else room)
    comments = _that_fit((f"- {text}" for text in item.comments), room - budget.estimate(description))
    text = head + description + (above + "\n".join(reversed(comments)) if comments else "")
    return text, [
        ("text_cut", len(description.split()), len(item.description.split())),
        ("comments_cut", len(comments), len(item.comments)),
    ]


def _fact_sheet(what, place, language, room):
    """The same for a place."""
    groups = {group: i18n.t(f"states.{known.name}", language) for group, known in states.GROUPS.items()}
    label = prompts.LABELS[language] | groups
    lines = [f"{label[what]}: {place.name}"]
    if place.period:
        lines.append(f"{label['period']}: {place.period[0]} - {place.period[1]}")
    lines += [f"{label[name]}: {count}" for name, count in place.counts.items()]
    lines.append(f"{label['titles']}:")
    titles = (
        " | ".join(filter(None, [f"- {title[:TITLE_LENGTH]}", groups.get(group), is_late and label["is_late"]]))
        for title, group, is_late in place.items
    )
    titles = _that_fit(titles, room - budget.estimate("\n".join(lines)))
    return "\n".join(lines + titles), [("lines_cut", len(titles), place.counts["total"])]


def _that_fit(lines, room):
    """The first of these lines, up to the one for which there is no room."""
    kept = []
    for line in lines:
        room -= budget.estimate(f"{line}\n")
        if room < 0:
            break
        kept.append(line)
    return kept
