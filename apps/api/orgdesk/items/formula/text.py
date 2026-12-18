# SPDX-License-Identifier: AGPL-3.0-only

"""Writes a stored tree back as a formula a person can read and edit (FR-19.6).

The stored tree keeps fields by ID, so a formula shows a field's current name after it is renamed. A field that is
gone, or whose name cannot be written in braces, is written by its ID: `{#…}`. Reading the text again gives the same
tree, apart from where each part was typed.
"""

from orgdesk.items.formula.parser import LEVELS

_PRIMARY = ("num", "text", "bool", "field", "builtin", "ref", "call")


def to_text(node, name_of):
    """`name_of(kind, id)` gives the name to show for a field or a built-in, or None to show its ID."""
    kind = node["k"]
    if kind == "num":
        return node["v"]
    if kind == "text":
        return '"' + node["v"].replace('"', '""') + '"'
    if kind == "bool":
        return "TRUE" if node["v"] else "FALSE"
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
