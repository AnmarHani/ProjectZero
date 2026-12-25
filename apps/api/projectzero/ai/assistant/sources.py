# SPDX-License-Identifier: AGPL-3.0-only

"""Reads what a sentence names: the lines that the model gets, and the place for what is made of them.

Both are picked by fixed words. The model cannot ask for anything, and it is never told the place.
"""

import re
from typing import NamedTuple
from uuid import UUID

from projectzero.ai import budget, config
from projectzero.ai.assistant import sight
from projectzero.ai.spelling import SAME_LETTER, same_spelling, stands_in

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
    r"\b(?:create|make|add)(?: (?:me|a|new|my|another))* personal (?:task|to-?do)\b",
    r"(?:أنشئ|إنشاء|أضف|إضافة|اعمل)(?: لي)? مهمة شخصية\b",
    r"\b(?:into|in|to|as)(?: (?:my|a|the))? personal (?:tasks?|to-?dos?)\b",
    r"(?:\b(?:إلى|في|ضمن) |\bك)(?:ال)?(?:مهام|مهمة)\w* (?:ال)?شخصي\w*",
)
BULLET = re.compile(r"^\s*(?:[-*•–]|\d{1,2}[.)])\s+")
CHECKBOX = re.compile(r"^(?:\[[ xX✓]\]|[☐☑☒✅✔✓□])\ufe0f?\s*")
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


def wants_personal(sentence):
    return bool(INTO_PERSONAL_TASKS.search(same_spelling(sentence)))


def fit(context_tokens):
    """About how many short lines the model reads at once, or None when its context size is unknown."""
    if not context_tokens:
        return None
    return min(MAX_LINES, int(context_tokens * budget.LINES_SHARE // SHORT_LINE_TOKENS))


def _sticky_lines(note):
    """Split the editor's plain text before applying either limit. Keep the ID for each separate proposal."""
    found = False
    for raw in note.text.splitlines():
        text = CHECKBOX.sub("", BULLET.sub("", raw.strip())).strip()
        if text:
            yield sight.Own(note.id, text)
            found = True
    if not found:
        # As before, count an empty or image-only sticky as skipped.
        yield sight.Own(note.id, "")


def lines(user, body):
    """`(lines, used, of)`: the last two are {source: how many} for each source that the sentence names.

    What has no text is left out. So is what no longer fits, and `used` is then less than `of`.
    """
    asked = INTO_PERSONAL_TASKS.sub(" ", same_spelling(sentence(body)))
    found = {}
    if STICKIES.search(asked):
        found["stickies"] = (line for note in sight.stickies(user) for line in _sticky_lines(note))
    if PERSONAL_TASKS.search(asked):
        found["personal"] = sight.personal_tasks(user)
    if notes := [line.strip() for line in body["text"].strip().split("\n")[1:] if line.strip()]:
        found["notes"] = [sight.Own(None, BULLET.sub("", line)) for line in notes]

    taken, used, total = [], dict.fromkeys(found, 0), dict.fromkeys(found, 0)
    room = config.for_capability("chat")["context_tokens"] * budget.LINES_SHARE
    for source, entries in found.items():
        for each in entries:
            total[source] += 1
            if room < 0 or len(taken) == MAX_LINES:
                continue
            text = _on_one_line(each.text)[:LINE_LENGTH].strip()
            if not text:
                continue
            line = Line(len(taken) + 1, KINDS[source], each.id, text, each.text)
            room -= budget.estimate(f"{line.n} | {line.kind} | {line.text}\n")
            if room >= 0:
                taken.append(line)
                used[source] += 1
    return taken, used, total


def _on_one_line(text):
    return " ".join(text.split())


def place(user, body):
    """Where new tasks go: the open project, else one that the sentence names, else None for the personal tasks.

    Only a project counts in which the person may add work items. Another one is as good as none.
    """
    asked = sentence(body)
    if wants_personal(asked):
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
