# SPDX-License-Identifier: AGPL-3.0-only

"""Rows of the tables in the guide that come from the code, so that none of them can be out of date. In the guide,
`<!-- questions -->` stands where the rows go."""

from projectzero.auto.flow import steps
from projectzero.forms import definition
from projectzero.ins import spec


def _names(some):
    return ", ".join(f"`{name}`" for name in some) or "-"


def _rows(rows):
    return "\n".join(f"| {' | '.join(row)} |" for row in rows)


def questions():
    """What a question of a form can be, with the settings of its own."""
    return _rows((f"`{kind}`", _names(settings)) for kind, settings in definition.TYPES.items())


def sources():
    """What a card of a dashboard can count, by what it splits, over which dates, and what it adds up."""
    return _rows(
        (f"`{source}`", *(_names(sorted(some.get(source, ()))) for some in (spec.GROUPS, spec.DATES, spec.MEASURES)))
        for source in spec.SOURCES
    )


def triggers():
    """What starts an automation, with its settings."""
    found = sorted((step for step in steps.KINDS.values() if step.is_trigger), key=lambda step: step.kind)
    return _rows((f"`{step.kind}`", _names(dict.fromkeys(field.key for field in step.fields))) for step in found)


TABLES = {"questions": questions, "sources": sources, "triggers": triggers}


def filled(text):
    for name, rows in TABLES.items():
        text = text.replace(f"<!-- {name} -->", rows())
    return text
