# SPDX-License-Identifier: AGPL-3.0-only

"""What the tools know: for each kind of thing, how it is found, read, made, changed, commented on and reported.

A handler gets `(names, given)` and returns what `answers.result` takes. With it stand the addresses that it cannot do
without, so a token is offered only the kinds for which it has the areas.
"""

from collections import defaultdict
from typing import NamedTuple

from projectzero.mcp.arguments import in_western_digits, problems_of_fields
from projectzero.mcp.calls import Stop, may
from projectzero.mcp.names import code_in
from projectzero.mcp.writing import to_markdown, would_lose

PAGE = 25
# Characters of a long text in one answer.
TEXT = 8_000
# What the fields of several kinds take.
WORDS, WORDS_OR_NOTHING = {"type": "string"}, {"type": ["string", "null"]}
DAY_OR_NOTHING = {"type": ["string", "null"], "format": "date"}
NAMES = {"type": ["array", "string", "null"], "items": WORDS}
YES_OR_NO = {"type": "boolean"}


class Handler(NamedTuple):
    run: object
    about: str
    needs: tuple
    # {name in `fields`: its schema}
    fields: dict
    # Whether people made more fields, which only the handler knows.
    has_more: bool

    def line(self):
        """What an agent reads of it in the description of the tool."""
        names = [name + _choices(rule) for name, rule in self.fields.items()]
        fields = f"fields: {', '.join(names)}" if names else ""
        return "; ".join(part for part in (self.about, fields) if part)


def _choices(rule):
    if "enum" in rule:
        return f" ({', '.join(str(one).lower() for one in rule['enum'])})"
    return " (true, false)" if rule == YES_OR_NO else ""


# {tool: {kind: Handler}}
HANDLERS = defaultdict(dict)


def handles(tool, kind, about, *needs, fields=None, has_more_fields=False):
    """`needs` are addresses as in the table: "GET projects/<uuid:pk>"."""

    def register(run):
        there = tuple(tuple(need.split(" ", 1)) for need in needs)
        HANDLERS[tool][kind] = Handler(run, about, there, fields or {}, has_more_fields)
        return run

    return register


def offered(tool):
    """The handlers that this token has the areas for."""
    return {kind: one for kind, one in HANDLERS[tool].items() if all(may(*need) for need in one.needs)}


def meant(names, tool, given):
    """`(kind, what it is called)` for a `ref` such as CAFE-12, "doc:CAFE/<ID>" or a name with its `kind`."""
    ref, kind = given["ref"].strip(), given.get("kind")
    before, mark, rest = ref.partition(":")
    code = code_in(ref)
    if mark and any(before in kinds for kinds in HANDLERS.values()):
        kind, ref = before, rest.strip()
    elif not kind and ref.lower() == "me":
        kind = "me"
    elif not kind and code:
        kind = _kind_of(names, code[0])
    if not kind:
        raise Stop(
            "kind is missing: what is this the name of?",
            f"Add kind, one of: {', '.join(offered(tool))}. Only a code such as CAFE-12 says it by itself.",
        )
    return kind, ref


def _kind_of(names, code):
    """Projects number their work items as departments do their requests."""
    if not may("GET", "requests/<str:ref>"):
        return "work_item"
    if not may("GET", "projects/<uuid:pk>"):
        return "request"
    return "work_item" if any(row["code"].upper() == code for row in names.projects) else "request"


def run(names, tool, kind, given):
    there = offered(tool)
    if kind in there:
        return there[kind].run(names, {**given, "fields": _fields(there[kind], given)})
    if kind in HANDLERS[tool]:
        raise Stop(f"This token has no area for this: {tool} with a {kind}.", "Whoever made the token can add areas.")
    raise Stop(f"{tool} does not work with a {kind}.", f"It works with: {', '.join(there)}.")


def _fields(handler, given):
    fields = in_western_digits(handler.fields, given.get("fields") or {})
    if not handler.has_more:
        refuse_unknown(fields, handler.fields)
    if wrong := list(problems_of_fields(handler.fields, fields)):
        raise Stop(f"In fields: {' '.join(wrong)}", "Correct this and call again. Nothing was changed.")
    return fields


# Used by many handlers


def refuse_unknown(fields, known):
    """People gave some fields their names, so those stand with what people wrote."""
    if wrong := [name for name in fields if name not in known]:
        raise Stop(
            "There are no such fields here.",
            "Choose from the fields in content." if known else "Leave fields out.",
            {"unknown": wrong, "fields": list(known)},
        )


def page_of(given):
    return given.get("page") or 1


def more(tool, given, has_more):
    """The sentence that leads to the next page."""
    return f"There is more: call {tool} again with page={page_of(given) + 1}." if has_more else None


def part_of(text, given):
    """`(the part of a long text that this page asks for, whether more follows)`"""
    start = (page_of(given) - 1) * TEXT
    return text[start : start + TEXT], len(text) > start + TEXT


def keep_the_rest(before, given):
    """Stops a new text that would take away what the agent has not seen. `before` is the HTML of the old one."""
    if given["fields"].get("replace_all"):
        return
    pages = -(-len(to_markdown(before)) // TEXT)
    if would_lose(before):
        reason = "This text has pictures, tables, mentions or other parts that a new text would take away."
    elif pages > 1:
        reason = f"This text has {pages} pages in read, and a new text takes the place of all of them."
    else:
        return
    raise Stop(reason, 'If that is wanted, call again with "replace_all": true in fields.')


def by_name(pairs):
    """`{name: value}` in which two questions of the same name stay two: "Why" and "Why (2)"."""
    found = {}
    for name, value in pairs:
        apart, number = name, 1
        while apart in found:
            number += 1
            apart = f"{name} ({number})"
        found[apart] = value
    return found


def listed(value):
    """One value or a list of them."""
    return value if isinstance(value, list) else [] if value in (None, "") else [value]
