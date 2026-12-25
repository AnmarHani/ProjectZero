# SPDX-License-Identifier: AGPL-3.0-only

"""From the words of people to IDs, and back: projects, people, statuses, labels, modules, cycles and departments.

Each list is asked for once in a call of a tool, and only as this token may read it.
"""

import json
import re
from datetime import datetime
from functools import cached_property
from uuid import UUID

from projectzero.ai.spelling import DIGITS, same_spelling
from projectzero.core import by_token, zones
from projectzero.mcp.calls import Calls, Stop, may
from projectzero.mcp.writing import called_in, to_html, with_mentions

_CODE = re.compile(r"\s*([A-Za-z0-9_]{1,16})-([0-9]{1,9})\s*")
MOST_SHOWN = 30
NOBODY = (
    "not_mentioned: no single reader of this comment has that name, so it stayed plain text and nobody got a notice. "
    "Write @ and the whole name, or @person:<ID>."
)


def is_id(text):
    try:
        return bool(UUID(str(text)))
    except ValueError:
        return False


def id_in(text):
    """The ID in "person:<ID>", which is how `find` writes it, or in a bare one. None for a name."""
    last = str(text).strip().rpartition(":")[2]
    return str(UUID(last)) if is_id(last) else None


def code_in(text):
    """`(code, number)` of a reference such as CAFE-12, also with Arabic digits, or None."""
    found = _CODE.fullmatch(str(text).translate(DIGITS))
    return found and (found[1].upper(), found[2])


def local(moment):
    """A time as the organization's clocks show it: 2026-03-31T14:30+03:00."""
    if not moment:
        return None
    moment = moment if isinstance(moment, datetime) else datetime.fromisoformat(moment)
    return moment.astimezone(zones.organization()).isoformat(timespec="minutes")


def _plain(text):
    return same_spelling(str(text)).translate(DIGITS)


def pick(kind, wanted, rows, names, *, exact, ref=None):
    """The one row that is meant, by its ID, its reference or a name. `names(row)` gives all names it goes by, the one
    to show first, and `ref(row)` how to write it so that it is no other.

    A part of a name is enough to look at something. Whoever changes something has to name it whole, so `exact`: else
    "Ali" would be Khalid as soon as there is no Ali.
    """
    ref = ref or (lambda row: f"{kind}:{row['id']}")
    word, id, what = _plain(wanted), id_in(wanted), kind.replace("_", " ")
    called = [(row, [_plain(name) for name in names(row) if name]) for row in rows]
    found = [row for row in rows if id == str(row["id"]) or word == _plain(ref(row))]
    found = found or [row for row, own in called if word in own]
    parts = [] if found or id else [row for row, own in called if word and any(word in name for name in own)]
    if not exact:
        found = found or parts
    if len(found) == 1:
        return found[0]
    shown = [{"name": next(filter(None, names(row)), None), "ref": ref(row)} for row in found or parts or rows]
    content = {"choices": shown[:MOST_SHOWN], "more": max(len(shown) - MOST_SHOWN, 0) or None}
    if found:
        raise Stop(f"This name fits more than one {what}.", "Write the ref of the one you mean.", content)
    if parts:
        raise Stop(
            f"No {what} has this very name, and nothing was changed.",
            "If one of the choices is meant for sure, write its ref. If not, ask the person you work for.",
            content,
        )
    raise Stop(f"There is no such {what} here, or this token may not see it.", "Choose one of the choices.", content)


class Names:
    """`exact` is for tools that change something."""

    def __init__(self, calls: Calls, exact=True):
        self.calls, self.exact, self._kept = calls, exact, {}

    def pick(self, kind, wanted, rows, names, ref=None):
        return pick(kind, wanted, rows, names, exact=self.exact, ref=ref)

    def get(self, path, **query):
        key = (path, *sorted(query.items()))
        if key not in self._kept:
            self._kept[key] = self.calls.get(path, **query)
        return self._kept[key]

    # Who asks

    @cached_property
    def me(self):
        return self.calls.get("me")

    # Projects

    @cached_property
    def projects(self):
        """`[{id, name, code}]`. A token for some places knows them from the tree."""
        if not may("GET", "projects"):
            return [
                {"id": str(node["id"]), "name": node["label"], "code": node["code"]}
                for node in _projects_in(self.calls.get("tree"))
            ]
        return [
            {"id": str(row["id"]), "name": row["name"], "code": row["identifier"]}
            for row in self.calls.get("projects")
            if not row["archived_at"]
        ]

    def project(self, wanted):
        return self.pick("project", wanted, self.projects, _name_and_code, ref=lambda row: row["code"])

    def project_or_only(self, wanted):
        """Without a name it is the only project there is."""
        if wanted:
            return self.project(wanted)
        if len(self.projects) == 1:
            return self.projects[0]
        raise Stop(
            "in is missing: which project?",
            "Give its code or its name.",
            {"choices": [{"name": row["name"], "ref": row["code"]} for row in self.projects][:MOST_SHOWN]},
        )

    def code_of(self, project_id):
        return next((row["code"] for row in self.projects if row["id"] == str(project_id)), None)

    # People

    def people(self, project_id=None):
        """`{ID: name}` of all people, or of those in the project for a token that may not see all."""
        if may("GET", "members"):
            return {str(row["member"]["id"]): row["member"]["display_name"] for row in self.get("members")}
        if not project_id or not may("GET", "projects/<uuid:project_id>/members"):
            return {}
        return {str(row["member"]): row["pz"]["name"] for row in self.get(f"projects/{project_id}/members")}

    def person(self, wanted, project_id=None):
        """The ID of a person."""
        if str(wanted).strip().lower() == "me":
            return str(by_token.current().user_id)
        rows = [{"id": id, "name": name} for id, name in self.people(project_id).items()]
        if not rows and (id := id_in(wanted)):
            return id
        return self.pick("person", wanted, rows, _name)["id"]

    def member(self, wanted, project_id):
        """The ID of somebody in the project, for what only its members can be given."""
        if str(wanted).strip().lower() == "me":
            return str(by_token.current().user_id)
        rows = [
            {"id": str(row["member"]), "name": row["pz"]["name"]} for row in self.get(f"projects/{project_id}/members")
        ]
        return self.pick("person", wanted, rows, _name)["id"]

    def called(self, ids, project_id=None):
        known = self.people(project_id)
        return [known.get(str(id), str(id)) for id in ids if id]

    # What a project has

    def states(self, project_id):
        return self.get(f"projects/{project_id}/states")

    def state(self, wanted, project_id):
        return self.pick("status", wanted, self.states(project_id), lambda row: (row["name"], row.get("name_ar")))["id"]

    def state_name(self, id, project_id):
        return next((row["name"] for row in self.states(project_id) if str(row["id"]) == str(id)), None)

    def label(self, wanted, project_id):
        return self.pick("label", wanted, self.get(f"projects/{project_id}/labels"), _name)["id"]

    def part(self, kind, wanted, project_id):
        """A cycle or a module."""
        return self.pick(kind, wanted, self.get(f"projects/{project_id}/{kind}s"), _name)["id"]

    def part_names(self, kind, ids, project_id):
        if not ids:
            return []
        known = {str(row["id"]): row["name"] for row in self.get(f"projects/{project_id}/{kind}s")}
        return [known.get(str(id), str(id)) for id in ids]

    def item(self, wanted):
        """A work item by its reference."""
        code = code_in(wanted)
        if not code:
            raise Stop("This is not the reference of a work item.", "Write it like CAFE-12. find gives it as ref.")
        return self.get(f"work-items/{code[0]}-{code[1]}")

    # Departments

    def department(self, wanted):
        rows = self.get("departments")["results"]
        return self.pick(
            "department",
            wanted,
            rows,
            lambda row: (row["name"]["label"], row["code"], *_both(row["name"])),
            ref=lambda row: row["code"],
        )

    # Fields that the organization made, and the questions of requests. `field` has id, type, options and called.

    def fields(self, project_id):
        """Those of a project. A token for some places cannot ask for them."""
        if not may("GET", "fields"):
            return []
        found = self.get("fields", place=json.dumps({"project": str(project_id)}))["results"]
        return [{**field, "called": (field["name"]["label"], *_both(field["name"]))} for field in found]

    def value(self, field, given, project_id=None):
        """What an answer is called, as the server keeps it."""
        if given in (None, "", []):
            return None
        several = given if isinstance(given, list) else [given]
        match field["type"]:
            case "dropdown":
                return self._option(field, given)
            case "labels":
                return [self._option(field, each) for each in several]
            case "person":
                return self.person(given, project_id)
            case "people":
                return [self.person(each, project_id) for each in several]
            case "department":
                return self.department(given)["id"]
            case "relation":
                return self.item(given)["id"]
            case "file" | "files":
                raise Stop(
                    "This field takes a file, which no tool can send.",
                    "It is added in the app.",
                    {"field": field["called"][0]},
                )
        return given

    def _option(self, field, wanted):
        options = [each for each in field["options"] if not each.get("archived")]
        return self.pick("option", wanted, options, lambda each: (each["label"]["label"], *_both(each["label"])))["id"]

    def shown(self, field, value, project_id=None):
        several = value if isinstance(value, list) else [value]
        match field["type"]:
            case "dropdown" | "labels":
                known = {str(each["id"]): each["label"]["label"] for each in field["options"]}
                return ", ".join(known.get(str(one), str(one)) for one in several)
            case "person" | "people":
                return ", ".join(self.called(several, project_id))
            case "department" | "file" | "files" | "relation":
                return ", ".join(str(one.get("name") or "private") for one in several if isinstance(one, dict))
        return value


def comment_of(text, readers):
    """The text of a comment as the server keeps it, and what the answer tells of the people it names. `readers(words)`
    gives `{ID: name}` of those who will read it, at least of whoever has one of the words in the name."""
    words = called_in(text)
    people = readers(words) if words else {}
    html, named, nobody = with_mentions(to_html(text), people)
    told = {"mentioned": [people[id] for id in named] or None, "not_mentioned": [f"@{word}" for word in nobody] or None}
    return html, told, NOBODY if nobody else None


def _name(row):
    return (row["name"],)


def _name_and_code(row):
    return row["name"], row["code"]


def _both(name):
    return name["en"], name["ar"]


def _projects_in(tree):
    def inside(nodes):
        for node in nodes:
            if node["kind"] in ("project", "list"):
                yield node
            yield from inside(node.get("children", ()))

    yield from inside(tree["projects"])
    for department in tree["departments"]:
        yield from inside(department["children"])
