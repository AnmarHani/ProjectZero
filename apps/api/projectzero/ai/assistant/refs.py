# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Resolve only the rows the person named. A model cannot widen the selection."""

import json
import re
from datetime import date
from typing import NamedTuple
from uuid import UUID

from django.utils.crypto import salted_hmac

from projectzero.ai import dates, states
from projectzero.ai.assistant import router, sight, sources
from projectzero.ai.spelling import SAME_LETTER, same_spelling


class Target(NamedTuple):
    id: UUID
    kind: str
    title: str
    ref: str | None
    project_id: UUID | None
    values: dict
    state: str = ""
    revision: str | None = None

    def line(self, n):
        due = self.values.get("target_date") or self.values.get("due_on")
        title = " ".join(self.title.split())[:120]
        text = " | ".join(filter(None, [self.ref, title, self.state, due]))
        return sources.Line(n, self.kind, self.id, text, text)


def move_revision(task):
    """Bind the content published by items.personal.move without putting private notes inside a readable token."""
    content = [
        str(task.id),
        str(task.owner_id),
        task.title,
        task.notes,
        task.checklist,
        task.priority,
        task.due_on and task.due_on.isoformat(),
    ]
    return salted_hmac(
        "projectzero.ai.personal.move", json.dumps(content, sort_keys=True), algorithm="sha256"
    ).hexdigest()


def _words(pattern):
    return re.compile(pattern.translate(SAME_LETTER))


THIS = _words(r"\b(?:this|it|here|هذا|هذه|الحالية|الحالي)\b")
THESE = _words(r"\b(?:these|those|them|all of them|هؤلاء|هذه|كلها|جميعها|كلهم)\b")
QUOTE = re.compile(r"""["“«]([^"“”«»]+)["”»]|(?<!\w)'([^']+)'(?!\w)""")
ASSIGNED = _words(r"\b(?:my (?:tasks|work items)|assigned to me|مهامي|المسندة إلي)\b")
MAKE = _words(r"^(?:please )?(?:create|make|add|turn|convert|أنشئ|أضف|حول)\b")
CHANGE = _words(
    r"\b(?:change|set|move|put|rename|assign|complete|finish|mark|update|comment|split|"
    r"غير|انقل|أكمل|أتمم|أغلق|عدل|علق|قسم|ضع|أسند)\b"
)
SPLIT = _words(r"\b(?:split|break down|sub[- ]?(?:tasks?|(?:work )?items?)|قسم|تقسيم|فرعية)\b")
MOVE = _words(r"\b(?:move|transfer|انقل|نقل|حول)\b")
ORDINAL = _words(
    r"\b(?:the )?(first|last|second|third|fourth|fifth|أول|آخر|"
    r"الأول|الأولى|الأخير|الأخيرة|الثاني|الثانية|الثالث|الثالثة)\b"
    r"(?: (one|two|three|four|five|اثنين|اثنتين|ثلاث|ثلاثة|\d{1,2}))?"
)
MULTIPLE = _words(r"(?<![\w-])\d{1,2}(?:(?:\s*(?:and|و|[,،])\s*)\d{1,2})+(?![\w-])")
COUNTS = {
    same_spelling(w): n
    for n, words in enumerate(
        (
            "",
            "one first أول الأول الأولى",
            "two second اثنين اثنتين الثاني الثانية",
            "three third ثلاث ثلاثة الثالث الثالثة",
            "four fourth",
            "five fifth",
        )
    )
    for w in words.split()
}


def positions(text, numbers):
    """Return the requested positions, or None when the sentence did not specify any."""
    line = same_spelling(text)
    if match := MULTIPLE.search(line):
        return [int(part) for part in re.findall(r"\d+", match[0]) if int(part) in numbers]
    if match := ORDINAL.search(line):
        which, many = match.groups()
        count = int(many) if many and many.isdigit() else COUNTS.get(many, 1)
        if which in ("last", "اخر", "الاخير", "الاخيره"):
            return numbers[-count:] if count else []
        first = COUNTS[which]
        return numbers[first - 1 : first - 1 + count]
    return None


def _codes(line):
    return list(dict.fromkeys(code.upper() for code in router.ITEM_CODE.findall(line)))


def names(text, where, lines):
    """Keep new tasks, conversions of notes and unrelated quoted titles in the existing creation flow."""
    line = same_spelling(text)
    if sources.names_stickies(text):
        return False
    if SPLIT.search(line) or (_codes(line) and not MAKE.match(line)):
        return True
    if MAKE.match(line) and not re.search(r"\b(?:comment|تعليق)\b", line):
        return False
    return bool(
        _codes(line)
        or (lines and (positions(line, []) is not None or THESE.search(line)))
        or (where.get("item") and THIS.search(line))
        or (where.get("items") and (THESE.search(line) or THIS.search(line)))
        or (
            CHANGE.search(line)
            and (
                THIS.search(line)
                or THESE.search(line)
                or QUOTE.search(text)
                or ASSIGNED.search(line)
                or sources.PERSONAL_TASKS.search(line)
            )
        )
    )


def find(user, text, where, lines):
    """Read the current rows afresh, preserving the order of explicit codes, page IDs or numbered results."""
    line = same_spelling(text)
    codes = _codes(line)
    if codes:
        found = {target.ref: target for target in sight.work_targets(user, codes=codes[: sources.MAX_LINES])}
        return [found[code] for code in codes[: sources.MAX_LINES] if code in found]
    quote = QUOTE.search(text)
    if quote and not THIS.search(line):
        title = next(value.strip() for value in quote.groups() if value)
        if not title:
            return []
        if sources.PERSONAL_TASKS.search(line):
            return sight.private_targets(user, title=title)
        if where.get("project"):
            return sight.work_targets(user, project_id=where["project"], title=title)
        return []
    numbered = {row["n"]: (row["kind"], row.get("id")) for row in lines[:50]}
    selected = positions(text, sorted(numbered))
    if numbered and (selected is not None or (THESE.search(line) and not where.get("items"))):
        keys = [numbered[n] for n in (selected if selected is not None else sorted(numbered))]
        return reread(user, keys)
    if where.get("item") and (THIS.search(line) or SPLIT.search(line) or router.SUMMARIZE.match(line)):
        return sight.work_targets(user, ids=[where["item"]])
    if where.get("items") and (THESE.search(line) or THIS.search(line)):
        return reread(user, [("item", id) for id in where["items"][:50]])
    if sources.PERSONAL_TASKS.search(line):
        tasks = sight.private_targets(user)
        selected = positions(text, list(range(1, len(tasks) + 1)))
        return tasks if selected is None else [tasks[i - 1] for i in selected]
    if ASSIGNED.search(line):
        return sight.work_targets(user, assigned=True)
    return []


def reread(user, keys, *, lock=False):
    keys = list(dict.fromkeys((kind, str(id)) for kind, id in keys if id))
    items = [id for kind, id in keys if kind == "item"]
    tasks = [id for kind, id in keys if kind == "personal"]
    targets = sight.work_targets(user, ids=items, lock=lock) if items else []
    if tasks:
        targets += sight.private_targets(user, ids=tasks, lock=lock)
    found = {(row.kind, str(row.id)): row for row in targets}
    return [found[key] for key in keys if key in found]


def project_destination(line, places):
    """A weekday, state, cycle or module is a destination within a project."""
    move = MOVE.search(line)
    if not move or not (match := re.search(r"\b(?:to|into|الي) (.+)$", line[move.end() :])):
        return None
    destination = match[1].strip(".!?؟ ")
    if re.search(r"\b(?:cycle|module|parent|دوره|وحده|تحت)\b", destination):
        return None
    name = re.split(r" (?:and|then|ثم) |[,،]", destination, maxsplit=1)[0].strip()
    if states.group(name) or dates.read(name, date.today()) or any(states.match(name, p.states)[0] for p in places):
        return None
    return destination
