# SPDX-License-Identifier: AGPL-3.0-only

"""Summaries of a work item, and of a cycle, a module or a project for a period. Code counts, the model only words it.

Nothing that is sent or received is stored or logged.
"""

from contextlib import aclosing
from datetime import datetime, time, timedelta
from typing import NamedTuple

from django.db.models import Count, Q
from django.utils import timezone

from orgdesk.ai import budget, config, dates, prompts, sse, states
from orgdesk.ai.assistant import ask
from orgdesk.ai.clean import from_html
from orgdesk.core import i18n
from orgdesk.core.errors import NotFound
from orgdesk.org import access
from plane.db.models import Cycle, Issue, IssueComment, Module, StateGroup

# Room for five short sentences.
ANSWER_TOKENS = 300
TITLE_LENGTH = 120
MOST_TITLES = 500


class Item(NamedTuple):
    title: str
    description: str
    # The newest first, without those that have no text.
    comments: list


class Place(NamedTuple):
    name: str
    # The first and the last day, or None.
    period: tuple | None
    # {what is counted: how many}: `total`, each group of `states.GROUPS`, `late`, and for a period `finished`, `added`.
    counts: dict
    # (title, group of its state, whether it is late), the last changed first.
    items: list


def run(user, what, id, period=None, emit=sse.event):
    """The events `waiting`, `note` and `delta` of a summary, for a kind of the assistant (`assistant/ask.py`), which
    adds `done` and `error`. `what` is `item`, `cycle`, `module` or `project`.

    `period` is the first and the last day. Without it a cycle and a module have their own dates, and a project is
    described only as it is now. What this person cannot open is refused here with a `NotFound`.
    """
    room = int(config.get()["context_tokens"] * budget.TEXT_SHARE)
    if what == "item":
        item = _item(user, id)
        language = prompts.language_of(" ".join([item.title, item.description, *item.comments]))
        text, notes = _written_out(item, language, room)
    else:
        language = i18n.locale_of(user)
        text, notes = _fact_sheet(what, _place(user, what, id, period), language, room)
    messages = prompts.summary("item" if what == "item" else "place", text, language)
    return _events(user, emit, notes, messages)


async def _events(user, emit, notes, messages):
    for code, used, of in notes:
        if used < of:
            yield emit("note", {"code": code, "used": used, "of": of})
    async with aclosing(ask.written(user, emit, messages, max_tokens=ANSWER_TOKENS)) as answer:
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


# What is read, always as the person who asks


def _open_items(user):
    """The projects that the person reads through a role, and the work items there. A request is in none of them, and
    what is open through emergency access alone is left out."""
    projects, _ = access.readable(user.id)
    return projects, Issue.issue_objects.filter(project__in=projects)


def _item(user, id):
    _, items = _open_items(user)
    item = items.filter(id=id).first()
    if not item:
        raise NotFound()
    comments = IssueComment.objects.filter(issue=item).order_by("-created_at").values_list("comment_html", flat=True)
    return Item(item.name, from_html(item.description_html), [text for text in map(from_html, comments) if text])


def _place(user, what, id, period):
    projects, items = _open_items(user)
    if what == "project":
        place = projects.filter(id=id, archived_at=None).first()
        items = items.filter(project=id)
    else:
        model, link = {"cycle": (Cycle, "issue_cycle"), "module": (Module, "issue_module")}[what]
        place = model.objects.filter(id=id, project__in=projects).first()
        items = items.filter(**{f"{link}__{what}": id, f"{link}__deleted_at": None})
    if not place:
        raise NotFound()

    today, closed = dates.today(), (StateGroup.COMPLETED, StateGroup.CANCELLED)
    period = period or _own_period(what, place)
    counted = {group: Q(state__group=group) for group in states.GROUPS}
    counted["late"] = Q(target_date__lt=today) & ~Q(state__group__in=closed)
    if period:
        counted |= {"finished": _within("completed_at", period), "added": _within("created_at", period)}
    counts = items.aggregate(total=Count("id"), **{name: Count("id", filter=which) for name, which in counted.items()})
    rows = items.order_by("-updated_at").values_list("name", "state__group", "target_date")[:MOST_TITLES]
    listed = [(name, group, bool(due and due < today and group not in closed)) for name, group, due in rows]
    return Place(place.name, period, counts, listed)


def _own_period(what, place):
    if what == "cycle" and place.start_date and place.end_date:
        return tuple(timezone.localdate(moment, dates.zone()) for moment in (place.start_date, place.end_date))
    if what == "module" and place.start_date and place.target_date:
        return place.start_date, place.target_date
    return None


def _within(column, period):
    first, last = period
    begin, end = (datetime.combine(day, time.min, dates.zone()) for day in (first, last + timedelta(days=1)))
    return Q(**{f"{column}__gte": begin, f"{column}__lt": end})
