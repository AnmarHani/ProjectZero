# SPDX-License-Identifier: AGPL-3.0-only

"""Finds the person or the label that a word names, among those that the caller gives. Nothing is read here."""

from orgdesk.ai.assistant.help import same_spelling

NAMES = ("display_name", "first_name", "name", "name_ar")


def match(word, candidates):
    """`(id, None)`, `(id, "guess")` when a question mark follows the word, or `(None, code)`.

    A candidate is a dictionary: `id` with `display_name`, `first_name` and `email` for a person, or with `name` and
    `name_ar` (`items/second_names.py`) for a label. Case and Arabic marks do not count, but the whole name has to fit.
    """
    asked = same_spelling(word)
    name = asked.rstrip("?؟ ")
    found = {candidate["id"] for candidate in candidates if {asked, name} & _names(candidate)}
    if len(found) != 1:
        return None, "several_found" if found else "nobody_found"
    return found.pop(), None if name == asked else "guess"


def _names(candidate):
    names = [candidate.get(key) for key in NAMES]
    names.append((candidate.get("email") or "").partition("@")[0])
    return {same_spelling(name) for name in names if name}
