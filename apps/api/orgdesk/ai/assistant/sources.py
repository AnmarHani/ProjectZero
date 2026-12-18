# SPDX-License-Identifier: AGPL-3.0-only

"""Reads what a sentence names: the lines that the model gets, and the place for what is made of them.

Both are picked by fixed words. The model cannot ask for anything, and it is never told the place.
"""

import re
from typing import NamedTuple
from uuid import UUID

from orgdesk.ai import budget, config
from orgdesk.ai.assistant import sight
from orgdesk.ai.spelling import SAME_LETTER, same_spelling, stands_in

MAX_LINES = 20
LINE_LENGTH = 160
# A short line with its number and kind, as the settings page counts them.
SHORT_LINE_TOKENS = 50

# {what the panel calls a source: the kind of its lines}
KINDS = {"stickies": "sticky", "personal": "personal", "notes": "note"}
# Only the person writes these, so their text counts as the person's own words.
OWN = frozenset(KINDS.values())


def _pattern(*parts):
    return re.compile("|".join(parts).translate(SAME_LETTER))


STICKIES = _pattern(
    *(r"\bstickies\b", r"\b(?:my|the|this|each|every|all) sticky\b", r"\bsticky notes?\b"),
    r"ملاحظ\w* (?:ال)?لاصق",
)
PERSONAL_TASKS = _pattern(r"\bpersonal (?:tasks?|to-?dos?)\b", r"(?:مهام|مهمة)\w* (?:ال)?شخصي")
INTO_PERSONAL_TASKS = _pattern(
    r"\b(?:into|in|to|as)(?: (?:my|a|the))? personal (?:tasks?|to-?dos?)\b",
    r"(?:\b(?:إلى|في|ضمن) |\bك)(?:ال)?(?:مهام|مهمة)\w* (?:ال)?شخصي\w*",
)
BULLET = re.compile(r"^\s*(?:[-*•–]|\d{1,2}[.)])\s+")
# "Turn my stickies into tasks" does not mean a project that somebody called "Tasks".
NO_PROJECT = {
    same_spelling(name)
    for name in ("task", "tasks", "work item", "work items", "stickies", "notes", "مهام", "المهام", "ملاحظات")
}


class Line(NamedTuple):
    n: int
    kind: str
    id: UUID | None
    # What the model gets, and all that is written there.
    text: str
    whole: str

    @property
    def is_cut(self):
        return len(self.text) < len(_on_one_line(self.whole))


def sentence(body):
    """What the person wants. The lines below it are notes that they pasted."""
    return body["text"].strip().partition("\n")[0].strip()


def names_stickies(sentence):
    return bool(STICKIES.search(same_spelling(sentence)))


def fit(context_tokens):
    """About how many short lines the model reads at once, or None when its context size is unknown (TK-229)."""
    if not context_tokens:
        return None
    return min(MAX_LINES, int(context_tokens * budget.LINES_SHARE // SHORT_LINE_TOKENS))


def lines(user, body):
    """`(lines, used, of)`: the last two are {source: how many} for each source that the sentence names.

    What has no text is left out. So is what no longer fits, and `used` is then less than `of`.
    """
    asked = INTO_PERSONAL_TASKS.sub(" ", same_spelling(sentence(body)))
    found = {}
    if STICKIES.search(asked):
        found["stickies"] = sight.stickies(user)
    if PERSONAL_TASKS.search(asked):
        found["personal"] = sight.personal_tasks(user)
    if notes := [line.strip() for line in body["text"].strip().split("\n")[1:] if line.strip()]:
        found["notes"] = [sight.Own(None, BULLET.sub("", line)) for line in notes]

    taken, used = [], dict.fromkeys(found, 0)
    room = config.get()["context_tokens"] * budget.LINES_SHARE
    for source, each in ((source, each) for source, all in found.items() for each in all):
        line = Line(len(taken) + 1, KINDS[source], each.id, _on_one_line(each.text)[:LINE_LENGTH].strip(), each.text)
        if not line.text:
            continue
        room -= budget.estimate(f"{line.n} | {line.kind} | {line.text}\n")
        if room < 0 or len(taken) == MAX_LINES:
            break
        taken.append(line)
        used[source] += 1
    return taken, used, {source: len(all) for source, all in found.items()}


def _on_one_line(text):
    return " ".join(text.split())


def place(user, body):
    """Where new tasks go: the open project, else one that the sentence names, else None for the personal tasks.

    Only a project counts in which the person may add work items. Another one is as good as none.
    """
    asked = sentence(body)
    if INTO_PERSONAL_TASKS.search(same_spelling(asked)):
        return None
    projects = sight.open_to_add(user)
    id = body["where"]["project"]
    if id not in projects:
        named = {
            id: name
            for id, name in projects.items()
            if same_spelling(name) not in NO_PROJECT and stands_in(name, asked)
        }
        longest = max(map(len, named.values()), default=0)
        id, *others = [id for id, name in named.items() if len(name) == longest] or [None]
        if others:
            return None
    return id and sight.project(user, id)
