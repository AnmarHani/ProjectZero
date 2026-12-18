# SPDX-License-Identifier: AGPL-3.0-only

"""Writes a stored tree back as a formula a person can read and edit (FR-19.6).

The stored tree keeps fields by ID, so a formula shows a field's current name after it is renamed. A field that is
gone, or whose name cannot be written in braces, is written by its ID: `{#…}`. Reading the text again gives the same
tree, apart from where each part was typed.

A template rule is written back the same way (design 11.14), and `describe` says what a rule made with the date picker
does, in a sentence in the person's language.
"""

from orgdesk.items.formula.parser import LEVELS

_PRIMARY = (
    "num",
    "text",
    "bool",
    "field",
    "builtin",
    "ref",
    "call",
    "date",
    "dur",
    "today",
    "start",
    "var",
    "item",
    "cycle",
)
# How a length of time is written back: `1 day`, `3 working days`.
_UNITS = {
    "days": ("day", "days"),
    "weeks": ("week", "weeks"),
    "months": ("month", "months"),
    "years": ("year", "years"),
    "working_days": ("working day", "working days"),
}
_ANCHORS = ("today", "start", "date", "var", "item", "cycle")


def to_text(node, name_of):
    """`name_of(kind, id)` gives the name to show for a field or a built-in, or None to show its ID."""
    kind = node["k"]
    if kind == "num":
        return node["v"]
    if kind == "text":
        return '"' + node["v"].replace('"', '""') + '"'
    if kind == "bool":
        return "TRUE" if node["v"] else "FALSE"
    if kind in ("today", "start"):
        return kind.upper()
    if kind == "date":
        return node["v"]
    if kind == "dur":
        one, many = _UNITS[node["unit"]]
        return f"{node['n']} {one if node['n'] == '1' else many}"
    if kind == "var":
        return "{{" + node["key"] + "}}"
    if kind == "item":
        return "{{#" + f"{node['n']}.{node['part']}" + "}}"
    if kind == "cycle":
        return "{{" + f"{node['key']}.{node['part']}" + "}}"
    if kind == "ref":
        return "{" + node["name"] + "}"
    if kind in ("field", "builtin"):
        name = name_of(kind, node["id"])
        if not name or "{" in name or "}" in name or name.startswith("#") or name != " ".join(name.split()):
            name = "#" + node["id"]
        return "{" + name + "}"
    if kind == "call":
        return node["fn"] + "(" + ", ".join(to_text(arg, name_of) for arg in node["args"]) + ")"
    if kind == "neg":
        arg = node["arg"]
        inner = to_text(arg, name_of)
        return "-" + (inner if arg["k"] in _PRIMARY else f"({inner})")
    ops = [node["op"]] if kind == "cmp" else node["ops"]
    level = LEVELS[ops[0]]
    parts = [_operand(arg, level, name_of) for arg in node["args"]]
    text = parts[0]
    for op, part in zip(ops, parts[1:]):
        text += f" {op} {part}"
    return text


def _operand(node, level, name_of):
    """An operand in parentheses when it binds no tighter than the operator around it, so that the tree comes back
    the same."""
    text = to_text(node, name_of)
    if node["k"] == "cmp" or (node["k"] == "chain" and LEVELS[node["ops"][0]] <= level):
        return f"({text})"
    return text


def describe(node, name_of, locale):
    """A sentence that says what a rule made with the date picker does, or None for a rule written by hand.

    The picker makes a date it names, the same moved by a number of days or a length of time, and either of these
    moved to a working day: `{{launch}} - 2 weeks`, `ONWORKDAY({{#3.due}} + 5, "next")`. `name_of("var", key)` gives
    a variable's label, and `name_of("cycle", key)` a cycle's name; either gives None to show the key.
    """
    from orgdesk.core import i18n

    if node["k"] == "call" and node["fn"] == "ONWORKDAY" and len(node["args"]) == 2:
        inner, direction = node["args"]
        rule = _moved(inner, name_of, locale)
        if rule is None or direction["k"] != "text" or direction["v"].lower() not in ("next", "previous"):
            return None
        return i18n.t(f"formulas.describe.{direction['v'].lower()}_working_day", locale, rule=rule) + "."
    rule = _moved(node, name_of, locale)
    return None if rule is None else rule + "."


def _moved(node, name_of, locale):
    from orgdesk.core import i18n

    if node["k"] in _ANCHORS:
        return i18n.t("formulas.describe.on", locale, anchor=_anchor(node, name_of, locale))
    if node["k"] != "chain" or len(node["ops"]) != 1 or node["ops"][0] not in "+-":
        return None
    anchor, by = node["args"]
    if anchor["k"] not in _ANCHORS:
        return None
    if by["k"] == "dur":
        count, unit = int(by["n"]), by["unit"]
    elif by["k"] == "num" and "." not in by["v"]:
        count, unit = int(by["v"]), "days"
    else:
        return None
    length = i18n.t(f"formulas.describe.{unit}.{plural(count)}", locale, n=count)
    side = "after" if node["ops"][0] == "+" else "before"
    return i18n.t(f"formulas.describe.{side}", locale, length=length, anchor=_anchor(anchor, name_of, locale))


def _anchor(node, name_of, locale):
    from orgdesk.core import i18n

    kind = node["k"]
    if kind in ("today", "start"):
        return i18n.t(f"formulas.describe.anchor.{kind}", locale)
    if kind == "date":
        return node["v"]
    if kind == "item":
        return i18n.t(f"formulas.describe.anchor.item_{node['part']}", locale, n=node["n"])
    name = name_of(kind, node["key"]) or node["key"]
    if kind == "var":
        return name
    return i18n.t(f"formulas.describe.anchor.cycle_{node['part']}", locale, name=name)


def plural(count):
    """The plural form of a count, as Arabic has them: one, two, few (3 to 10), many (11 to 99) and other. An English
    text gives the same words for the last three."""
    rest = abs(count) % 100
    if count == 1:
        return "one"
    if count == 2:
        return "two"
    if 3 <= rest <= 10:
        return "few"
    if 11 <= rest <= 99:
        return "many"
    return "other"
