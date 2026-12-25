# SPDX-License-Identifier: AGPL-3.0-only

"""The help center: the texts that the assistant answers from, in groups, with a drawing and what else fits.

A group for admins holds what only those need who run something. Its text is there for whoever holds the permission it
names, anywhere, or else may change the settings of the organization. For everybody else it does not exist.
"""

import json
from typing import NamedTuple

from projectzero.ai import prompts
from projectzero.ai.assistant import help, sight
from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.permissions import ORG_SETTINGS_MANAGE

MOST = 12


class Entry(NamedTuple):
    group: str
    is_for_admins: bool
    # The key of a drawing in `apps/web/projectzero/pictures/drawings.tsx`.
    picture: str
    # Addresses after the organization, where the text is offered first. "*" stands for any one part.
    places: list
    related: list
    # The name of a recorded clip, see `apps/web/projectzero/help/help-clip.tsx`.
    clip: str | None


_CATALOGUE = json.loads((help.FOLDER / "catalogue.json").read_text(encoding="utf-8"))["groups"]
ENTRIES = {
    key: Entry(
        group=group["key"],
        is_for_admins=group.get("admins", False),
        picture=article["picture"],
        places=article.get("places", []),
        related=article.get("related", []),
        clip=article.get("clip"),
    )
    for group in _CATALOGUE
    for key, article in group["articles"].items()
}


def open_to(user):
    """The keys of the texts that the person may read."""
    anywhere, texts = sight.held_anywhere(user), help._texts("en")
    return {
        key
        for key, entry in ENTRIES.items()
        if not entry.is_for_admins or (texts[key].permission or ORG_SETTINGS_MANAGE) in anywhere
    }


def shown(user):
    """Every group with its texts, without their bodies."""
    texts, allowed = help._texts(i18n.locale_of(user)), open_to(user)
    groups = [
        {
            "key": group["key"],
            "title": i18n.t(f"help.group.{group['key']}", i18n.locale_of(user)),
            "is_for_admins": group.get("admins", False),
            "articles": [
                {"key": key, "title": texts[key].title, "picture": ENTRIES[key].picture, "places": ENTRIES[key].places}
                for key in group["articles"]
                if key in allowed
            ],
        }
        for group in _CATALOGUE
    ]
    return [group for group in groups if group["articles"]]


def article(user, key):
    allowed = open_to(user)
    if key not in allowed:
        raise NotFound()
    locale, entry = i18n.locale_of(user), ENTRIES[key]
    texts = help._texts(locale)
    text = texts[key]
    return {
        "key": key,
        "title": text.title,
        "body": text.body,
        "page": help.page_for(user, text),
        "group": {"key": entry.group, "title": i18n.t(f"help.group.{entry.group}", locale)},
        "picture": entry.picture,
        "clip": entry.clip,
        "related": [{"key": other, "title": texts[other].title} for other in entry.related if other in allowed],
    }


def search(user, typed):
    """What fits, the best first, also while the last word is still being typed."""
    allowed, texts = open_to(user), help._texts(i18n.locale_of(user))
    # A text that the person may not read changes nothing, also not which way is searched.
    found = [key for key in _starts(typed) if key in allowed] or [key for key in help.search(typed) if key in allowed]
    return [{"key": key, "title": texts[key].title, "picture": ENTRIES[key].picture} for key in found[:MOST]]


def _starts(typed):
    """The keys of the texts where every typed word is the start of one, counted as in `help.search`."""
    language = prompts.language_of(typed)
    asked, found = help._words(typed, language), []
    for key, places in help._indexed(language).items():
        weights = (help.IN_TITLE, help.IN_WORDS, help.IN_BODY)
        worth = [
            max((weight for weight, words in zip(weights, places) if any(w.startswith(word) for w in words)), default=0)
            for word in asked
        ]
        if worth and all(worth):
            found.append((-sum(worth), len(places[0]), key))
    return [key for *_, key in sorted(found)]
