# SPDX-License-Identifier: AGPL-3.0-only

"""The conditions of a filter tree of Plane's shape, after Plane checked its structure and its depth.

Tree = {"and": [Tree, ...]} | {"or": [Tree, ...]} | {"not": Tree} | {"<key>__<lookup>": value, ...}
"""

OPERATORS = ("and", "or", "not")
MOST_CONDITIONS = 100


def operator(node):
    """The key of a group, `and`, `or` or `not` in any case as Plane's check reads it, or None for a leaf."""
    if len(node) == 1 and isinstance(key := next(iter(node)), str) and key.lower() in OPERATORS:
        return key
    return None


def conditions(node, path=()):
    """`(path, leaf, key, value)` for each condition, where `path` leads to its leaf, such as `("and", 0, "not")`."""
    if key := operator(node):
        word = key.lower()
        if word == "not":
            yield from conditions(node[key], (*path, word))
        else:
            for number, child in enumerate(node[key]):
                yield from conditions(child, (*path, word, number))
    else:
        for key, value in node.items():
            yield path, node, key, value


def dotted(*steps):
    """A path as it is answered: `and.0.not.priority__in`."""
    return ".".join(map(str, steps))
