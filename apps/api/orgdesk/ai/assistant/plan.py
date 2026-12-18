# SPDX-License-Identifier: AGPL-3.0-only

"""Makes an action of a step that the model wrote, or nothing. Code finds what each word stands for, and a word that
stands for nothing is left out with a mark. The mark codes are in `docs/design.md` 11.13, "Addresses"."""

from orgdesk.ai import dates, names, prompts, states
from orgdesk.ai.assistant import actions, sources
from orgdesk.ai.clean import Cleaner
from orgdesk.ai.spelling import same_spelling, stands_in

# What the columns and the address of a personal task take.
TITLE_LENGTH = 255
NOTES_LENGTH = 20_000
ME = {same_spelling(word) for word in ("me", "myself", "لي", "إليّ", "نفسي")}

STEPS = {}


def register_step(do, fn):
    """`fn(user, step, lines, place, own)` returns an action of `actions.make` or None. `own` are the person's words."""
    if do in STEPS:
        raise ValueError(f"{do!r} is registered already")
    STEPS[do] = fn


def check(user, step, lines, place, sentence=""):
    """The action, without its number and signature, or None for a step that is unknown or names what was not sent.

    `place` is what `sources.place` found. People and labels are taken only from the person's own words: from their
    `sentence` and from those lines that nobody else can write.
    """
    fn = STEPS.get(step["do"])
    own = "\n".join([sentence, *(line.text for line in lines if line.kind in sources.OWN)])
    return fn and fn(user, step, lines, place, own)


class _Found:
    """The fields of an action, and a mark for each word that gave none."""

    def __init__(self):
        self.fields, self.marks = {}, []

    def put(self, field, value, code=None, word=""):
        if value is not None:
            self.fields[field] = value
        if code:
            self.marks.append({"field": field, "code": code, "word": word})


def _create(user, step, lines, place, own):
    line = next((line for line in lines if line.n == step.get("from")), None)
    if lines and not line:
        return None
    # It is a personal task already, and a second one would only be a copy.
    if line and line.kind == sources.KINDS["personal"] and not place:
        return None
    found = _Found()
    _put_title(found, step.get("title", ""), line, own)
    if "title" not in found.fields:
        return None
    if (priority := step.get("priority", "").lower()) in prompts.PRIORITIES:
        found.put("priority", priority)
    if word := step.get("due"):
        day = dates.read(word, dates.today(user))
        found.put("target_date" if place else "due_on", day and day.isoformat(), None if day else "not_a_date", word)
    _put_status(found, step.get("status"), place)
    _put_people_and_labels(found, user, step, place, own)
    if place:
        found.put("project_id", str(place.id))
        found.put("description", line and line.whole)
    else:
        found.put("notes", line and line.whole[:NOTES_LENGTH])
    return actions.make(
        "item.create" if place else "personal.create",
        found.fields,
        marks=found.marks,
        **{"from": line and {"kind": line.kind, "n": line.n}},
        # Nobody but the person could read it so far.
        readers={"project_id": str(place.id), "members": place.members_count} if line and place else None,
    )


def _put_title(found, written, line, own):
    """The model's, or the beginning of the source when it wrote none."""
    cleaner = Cleaner(own)
    title = " ".join((cleaner.feed(written) + cleaner.rest()).split()) or (line.text if line else "")
    is_cut = len(title) > TITLE_LENGTH or bool(line and line.is_cut)
    found.put("title", title[:TITLE_LENGTH] or None, "cut" if is_cut else None)


def _put_status(found, word, place):
    if place:
        default = next((state for state in place.states if state["default"]), None)
        state, code = states.match(word, place.states) if word else (default, None)
        found.put("state_id", state and str(state["id"]), code, word)
    elif word:
        is_done = states.group(word) == "completed"
        found.put("done", is_done or None, None if is_done else "no_status_here", word)


def _put_people_and_labels(found, user, step, place, own):
    """A personal task has neither, so there every name fits nobody."""
    members, labels = (place.members, place.labels) if place else ([], [])
    who = step.get("who", "")
    if same_spelling(who) in ME:
        # A model likes to take this from "my stickies", where the person did not mean it.
        if any(stands_in(word, own) for word in ME) and user.id in (member["id"] for member in members):
            found.put("assignee_ids", [str(user.id)])
        who = ""
    _put_named(found, "assignee_ids", [who], members, own)
    _put_named(found, "label_ids", step.get("labels", []), labels, own)


def _put_named(found, field, words, candidates, own):
    ids = []
    for word in filter(None, words):
        if stands_in(word.rstrip("?؟ "), own):
            id, code = names.match(word, candidates)
        else:
            id, code = None, "not_your_words"
        if id and str(id) not in ids:
            ids.append(str(id))
        found.put(field, ids or None, code, word)


register_step("create", _create)
