# SPDX-License-Identifier: AGPL-3.0-only

"""How the parts of a public address are called in the reference: `projects/{project_id}/work-items/{work_item_id}`."""

import re

from projectzero.org.tokens.v1 import PREFIX

_PARAMETER = re.compile(r"<(?:(\w+):)?(\w+)>")
# `pk` says nothing, so the word before it does.
_AFTER = {
    "organization-views": "view_id",
    "members": "membership_id",
    "description-versions": "version_id",
    "intake": "work_item_id",
    "quick-links": "link_id",
    "stickies": "sticky_id",
}
_NAMES = {
    "issue_id": "work_item_id",
    "page_id": "doc_id",
    "asset_id": "file_id",
    "issue_identifier": "number",
    "version": "number",
    "estimate_point_id": "point_id",
}
_TYPES = {"uuid": {"type": "string", "format": "uuid"}, "int": {"type": "integer"}}


def _name(name, before):
    if name != "pk":
        return _NAMES.get(name, name)
    return _AFTER.get(before) or before.removeprefix("archived-").removesuffix("s").replace("-", "_") + "_id"


def parts(public):
    """The path with names in braces, and `[(name, schema)]` of them."""
    words, found = public.split("/"), []
    for index, word in enumerate(words):

        def named(match, before=words[index - 1]):
            name = _name(match[2], before)
            found.append((name, _TYPES.get(match[1], {"type": "string"})))
            return f"{{{name}}}"

        words[index] = _PARAMETER.sub(named, word)
    return "/".join(words), found


def key_of(row):
    """Under which the texts, the examples and the notes of a row are kept."""
    return f"{row.method} {parts(row.public)[0]}"


def path_of(row):
    return f"/{PREFIX}{parts(row.public)[0]}"


def operation_id(row):
    """One word for programs that make functions of the reference."""
    words = parts(row.public)[0].replace("-", "_").replace(".", "_").split("/")
    named = "_".join(word for word in words if not word.startswith("{"))
    return f"{row.method.lower()}_{named}" + ("_by_id" if words[-1].startswith("{") else "")
