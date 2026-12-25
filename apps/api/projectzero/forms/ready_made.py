# SPDX-License-Identifier: AGPL-3.0-only

"""Forms to start from, one file for each in `examples/`, with every text in both languages."""

import json
from pathlib import Path

from projectzero.forms import definition

_FILES = [
    json.loads(path.read_text(encoding="utf-8")) | {"key": path.stem}
    for path in Path(__file__).with_name("examples").glob("*.json")
]
EXAMPLES = {example["key"]: example for example in sorted(_FILES, key=lambda example: example["order"])}


def _in(locale, value):
    if isinstance(value, dict):
        if value.keys() == {"en", "ar"}:
            return value[locale]
        return {key: _in(locale, one) for key, one in value.items()}
    return [_in(locale, one) for one in value] if isinstance(value, list) else value


def form(key, locale):
    """The checked draft."""
    return definition.clean(_in(locale, EXAMPLES[key]["form"]) | {"language": locale})


def settings(key):
    return EXAMPLES[key]["settings"]


def listed(locale):
    return [
        {
            "key": key,
            "icon": example["icon"],
            "name": example["name"][locale],
            "about": example["about"][locale],
            "questions": len(definition.questions(form(key, locale))),
            "drawing": drawing(form(key, locale)),
        }
        for key, example in EXAMPLES.items()
    ]


def drawing(draft):
    """What a small picture of a form needs: its first questions, without their settings."""
    return [
        {
            "type": item["type"],
            "title": item["title"][:80],
            "options": len(item.get("options") or item.get("rows") or ()) or item.get("high") or 0,
        }
        for item in draft["items"][:4]
    ]
