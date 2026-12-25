# SPDX-License-Identifier: AGPL-3.0-only

"""The eight tools. Each has one level of risk, so that an agent can ask its person at the right moment: four only
read, two only add, one changes what is there, and one calls any address, also those that delete.

What stands here is for the agent: short, and the words to search for first. The titles are for people and stand in
`locale/…/mcp.json`.
"""

from projectzero.core.by_token import current
from projectzero.mcp import repeats
from projectzero.mcp.names import Names
from projectzero.mcp.tools import addresses, docs, forms, kinds, requests, rest, work  # noqa: F401 (they register)

_DAY = {"type": "string", "format": "date"}
_PAGE = {"type": "integer", "minimum": 1, "description": "Which page, if the answer before said there is more."}
_REF = {
    "type": "string",
    "maxLength": 300,
    "description": "What find gave as ref, such as CAFE-12, IT-14 or doc:CAFE/<ID>. A whole name works too, with kind.",
}
_IN = {"type": "string", "maxLength": 300, "description": "Where, by code or name. Its meaning depends on kind."}
_TITLE = {"type": "string", "maxLength": 255}
_TEXT = {
    "type": "string",
    "maxLength": 200_000,
    "description": "Markdown with headings, lists, checklists, quotes, code and links.",
}
_FIELDS = {"type": "object", "description": "What else it has, by name. The line of its kind says which."}
_AGAIN = {
    "type": "boolean",
    "description": "true if the very same thing is wanted a second time. Without it, repeating a call within "
    f"{repeats.MINUTES} minutes adds nothing and gives the ref of the first.",
}


class Tool:
    def __init__(self, about, properties, required, *, run=None, reads=False, destroys=False, repeats=False):
        self.about, self.properties, self.required, self._run = about, properties, required, run
        self.reads, self.adds = reads, not reads and not destroys
        self._hints = {
            "readOnlyHint": reads,
            "destructiveHint": destroys,
            "idempotentHint": reads or repeats,
            "openWorldHint": False,
        }
        self.name = None  # its key in TOOLS

    def offer(self):
        """`(description, input schema)` for this token, or None if it has no area for the tool."""
        properties, about = self.properties, self.about
        if self._run is None:
            there = kinds.offered(self.name)
            if not there:
                return None
            lines = [f"- {kind}: {line}" if (line := one.line()) else f"- {kind}" for kind, one in there.items()]
            about = f"{about}\n\nkind is one of:\n" + "\n".join(lines)
            properties = {"kind": {"type": "string", "enum": list(there)}, **properties}
        schema = {
            "type": "object",
            "properties": properties,
            "required": list(self.required),
            "additionalProperties": False,
        }
        return about, schema

    def hints(self):
        return self._hints

    def run(self, calls, given):
        names = Names(calls, exact=not self.reads)
        if self._run is not None:
            return self._run(names, given)
        kind = given.get("kind")
        if "ref" in self.required:
            kind, ref = kinds.meant(names, self.name, given)
            given = {**given, "ref": ref}
        return kinds.run(names, self.name, kind, given)


class CallApi(Tool):
    def hints(self):
        """A token that only reads cannot change anything here either."""
        if all(level == "read" for level in current().areas.values()):
            return {**self._hints, "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True}
        return self._hints


TOOLS = {
    "find": Tool(
        "Find or list work items, projects, docs, requests, approvals, forms, meetings, dashboards and people. "
        "Gives short rows with a ref for read and change, 25 on a page.",
        {
            "text": {"type": "string", "maxLength": 300, "description": "Words in the title or name."},
            "in": _IN,
            "status": {"type": "string", "maxLength": 100},
            "person": {"type": "string", "maxLength": 200, "description": "A name, or me."},
            "from": _DAY,
            "to": _DAY,
            "page": _PAGE,
        },
        ("kind",),
        reads=True,
    ),
    "read": Tool(
        'Read one thing with its text, fields and comments. ref = "me" tells who you are here, what this token may do '
        "and which projects there are: begin with it.",
        {"ref": _REF, "page": _PAGE},
        ("ref",),
        reads=True,
    ),
    "create": Tool(
        "Create a new work item, doc, request, time entry, meeting, form, dashboard or project. Changes nothing that "
        "is there already.",
        {"in": _IN, "title": _TITLE, "text": _TEXT, "fields": _FIELDS, "again": _AGAIN},
        ("kind",),
    ),
    "change": Tool(
        "Change something that is there: its title, text, status, assignees, dates and other fields, or decide an "
        "approval. What you send replaces what was there, null empties a field, and what you leave out stays. Never "
        "deletes the thing itself. A new text replaces the whole one: where that would lose pictures, tables, mentions "
        "or pages that you may not have read, it is refused until replace_all is true.",
        {"ref": _REF, "title": _TITLE, "text": _TEXT, "fields": _FIELDS},
        ("ref",),
        destroys=True,
        repeats=True,
    ),
    "comment": Tool(
        "Comment on a work item or a request. Others read it at once. @ and a person's whole name gives them a notice.",
        {"ref": _REF, "text": {**_TEXT, "maxLength": 20_000}, "private": {"type": "boolean"}, "again": _AGAIN},
        ("ref", "text"),
    ),
    "report": Tool(
        "Report figures: progress of projects, logged time, workload, requests, the cards of a dashboard, the answers "
        "to a form.",
        {
            "in": _IN,
            "text": {"type": "string", "maxLength": 300},
            "from": _DAY,
            "page": _PAGE,
        },
        ("kind",),
        reads=True,
    ),
    "look_up_api": Tool(
        "Look up an address of the API for what the other tools do not cover, such as cycles, modules, labels, "
        "automations, templates, clients, teams, roles or deleting. Gives its path, parameters and body for call_api.",
        {"words": {"type": "string", "maxLength": 200, "description": "What you want to do, in a few words."}},
        ("words",),
        run=addresses.look_up,
        reads=True,
    ),
    "call_api": CallApi(
        "Call any address of the API that this token opens. Look it up before with look_up_api. The only tool that can "
        'delete a thing: it does so at the addresses that look_up_api marks with "deletes", which are not only those '
        "with DELETE, and only after you say agreed=true. Ask the person first.",
        {
            "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
            "path": {
                "type": "string",
                "maxLength": 1000,
                "description": "As look_up_api gives it, such as projects/CAFE/states.",
            },
            "query": {"type": "object"},
            "body": {"type": ["object", "array"]},
            "agreed": {"type": "boolean", "description": "true after the person agreed that this deletes something."},
        },
        ("method", "path"),
        run=addresses.call,
        destroys=True,
    ),
}
for _name, _tool in TOOLS.items():
    _tool.name = _name
