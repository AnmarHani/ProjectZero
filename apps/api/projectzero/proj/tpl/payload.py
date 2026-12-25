# SPDX-License-Identifier: AGPL-3.0-only

"""The content of a template, format 1 ("The payload").

`validate(payload, kind)` is the one checker, used at publishing, at saving from something, and for the examples. It
answers every problem with where it is, so the editor can show each one at its place. `upgrade(payload)` brings an
older format to the newest when a version is read; a stored version is never rewritten.

Everything that points at something inside the template uses a number `n` that is never given twice in one template,
so deleting item 2 does not move what item 3 means. A rule (a date of a work item or a cycle, a date variable's
default) is read with the template dialect of the formula language.
"""

import json
import re
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from projectzero.items import effort
from projectzero.items.formula import check, kinds
from projectzero.items.formula.check import TemplateNames, Variable
from projectzero.items.formula.problems import TEMPLATE

FORMAT = 1
KINDS = ("work_item", "cycle", "project")
MOST_BYTES = 1_000_000
MOST_VARIABLES = 40
MOST_ITEMS = 500
MOST_LEVELS = 5
# In a Project template.
MOST = {"cycles": 20, "modules": 50, "labels": 100, "states": 30, "views": 30}
TITLE_LENGTH = 255
TEXT_LENGTH = 255
LONG_TEXT_LENGTH = 5000
DESCRIPTION_LENGTH = 100_000  # with its HTML
VARIABLE_TYPES = ("text", "long_text", "number", "money", "date", "person", "choice", "yes_no")
LINK_TYPES = ("FS", "SS", "FF", "SF", "relates_to")
MODULE_STATUSES = ("backlog", "planned", "in-progress", "paused", "completed", "cancelled")
FEATURES = ("cycles", "modules", "views", "pages", "intake", "time_tracking")
KEY = r"[a-z][a-z0-9_]{0,29}"
COLOR = r"#[0-9A-Fa-f]{6}"
CURRENCY = r"[A-Z]{3}"
# A variable or a date of the template inside a text: `Onboard {{employee}}`.
IN_TEXT = r"\{\{([^{}]*)\}\}"
ITEM_DATE = r"#(\d+)\.(start|due)"
CYCLE_DATE = r"cycle(\d+)\.(start|end)"
# What a rule may read: a variable's value has the type of its kind.
RULE_TYPES = {
    "number": kinds.T_NUMBER,
    "date": kinds.T_DATE,
    "yes_no": kinds.T_CHECKBOX,
    "text": kinds.T_TEXT,
    "long_text": kinds.T_TEXT,
}


def rule_type(variable):
    if variable.get("type") == "money" and isinstance(variable.get("currency"), str):
        return kinds.money(variable["currency"])
    return RULE_TYPES.get(variable.get("type"))


@dataclass(frozen=True)
class Problem:
    """`at` is the path to what is wrong, such as `items.2.due`. A problem inside a rule has the characters it covers
    and its text among the problems of the formula language."""

    at: str
    code: str
    params: dict = field(default_factory=dict)
    rule: tuple | None = None

    def message(self, locale):
        from projectzero.core import i18n

        params = {key: _shown(value, locale) for key, value in self.params.items()}
        if self.rule is not None:
            return i18n.t(f"formulas.problem.{self.code}", locale, **params)
        return i18n.t(f"templates.problem.{self.code}", locale, **params)

    def as_json(self, locale):
        found = {"at": self.at, "code": self.code, "message": self.message(locale)}
        if self.rule is not None:
            found["from"], found["to"] = self.rule
        return found


def _shown(value, locale):
    """A list of work items as people say it: `2 and 3`, `2، 3 و4`."""
    if not isinstance(value, list):
        return value
    from projectzero.core import i18n

    words = [str(each) for each in value]
    if len(words) < 2:
        return "".join(words)
    comma = i18n.t("templates.problem.comma", locale)
    return i18n.t("templates.problem.and", locale, first=comma.join(words[:-1]), last=words[-1])


class NewerFormat(Exception):
    """A version saved by a newer ProjectZero than this one."""


def upgrade(payload):
    """The newest format of a payload. Format 1 is the newest, so it is returned as it is."""
    format = payload.get("format") if isinstance(payload, dict) else None
    if isinstance(format, int) and format > FORMAT:
        raise NewerFormat(format)
    # Later formats add steps here: `_1_to_2`, and so on, each a copy.
    return payload


def counts(payload):
    """How much a version holds, for the list and the window that uses a template."""
    return {name: len(payload.get(name) or []) for name in ("variables", "items", "links", "cycles", "modules")}


def validate(payload, kind):
    """Every problem of a payload of a template of `kind`. An empty list means it may be published."""
    return _Checker(kind).run(payload)


class _Checker:
    def __init__(self, kind):
        self.kind = kind
        self.problems = []
        self.variables = {}
        self.items = {}
        self.cycles = {}
        self.modules = set()

    def problem(self, at, code, **params):
        self.problems.append(Problem(at, code, params))

    def run(self, payload):
        if not isinstance(payload, dict):
            self.problem("", "unreadable")
            return self.problems
        if payload.get("format") != FORMAT:
            newer = _whole(payload.get("format")) and payload["format"] > FORMAT
            self.problem("format", "newer_format" if newer else "unreadable")
            return self.problems
        if payload.get("kind") != self.kind:
            self.problem("kind", "wrong_kind")
            return self.problems
        if len(json.dumps(payload, ensure_ascii=False).encode()) > MOST_BYTES:
            self.problem("", "too_big", limit=MOST_BYTES // 1_000_000)
            return self.problems
        lists = {name: payload.get(name, []) for name in ("variables", "items", "links", "cycles", "modules")}
        for name, rows in lists.items():
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                self.problem(name, "unreadable")
                return self.problems
        self.variables_(lists["variables"])
        self.numbers(lists["items"], lists["cycles"], lists["modules"])
        self.names = TemplateNames(
            [Variable(key, _label(one), rule_type(one)) for key, one in self.variables.items()],
            items=self.items,
            cycles=[f"cycle{n}" for n in self.cycles],
        )
        for at, one in self._defaults():
            self.rule(at, one["rule"], only_today=True)
        self.places(lists["cycles"], lists["modules"], payload.get("project"))
        self.items_(lists["items"])
        self.links(lists["links"])
        self.loops(lists["items"], lists["cycles"])
        return self.problems

    # Variables

    def variables_(self, rows):
        if len(rows) > MOST_VARIABLES:
            self.problem("variables", "too_many_variables", limit=MOST_VARIABLES)
        for index, one in enumerate(rows):
            at = f"variables.{index}"
            key = one.get("key")
            if not _matches(KEY, key):
                self.problem(f"{at}.key", "variable_key")
                continue
            if key in self.variables:
                self.problem(f"{at}.key", "variable_key_twice", key=key)
                continue
            self.variables[key] = one
            name = _label(one)
            if not self.named(f"{at}.name", one.get("name"), TEXT_LENGTH):
                self.problem(f"{at}.name", "needs_name")
            type_ = one.get("type")
            if type_ not in VARIABLE_TYPES:
                self.problem(f"{at}.type", "variable_type", name=name)
                continue
            if type_ == "money" and not _matches(CURRENCY, one.get("currency")):
                self.problem(f"{at}.currency", "needs_currency", name=name)
            if type_ == "choice":
                self.options(at, one, name)
            if "required" in one and not isinstance(one["required"], bool):
                self.problem(f"{at}.required", "unreadable")
            if one.get("default") is not None:
                self.default(at, one, type_, name)

    def options(self, at, one, name):
        source = one.get("options_from")
        if source is not None:
            if source != "priority" and not (isinstance(source, dict) and _uuid(source.get("field"))):
                self.problem(f"{at}.options_from", "unreadable")
            return
        options = one.get("options")
        if not isinstance(options, list) or not options:
            self.problem(f"{at}.options", "needs_options", name=name)
            return
        keys = set()
        for index, option in enumerate(options):
            place = f"{at}.options.{index}"
            if not isinstance(option, dict) or not _matches(KEY, option.get("key")):
                self.problem(f"{place}.key", "option_key", name=name)
                continue
            if option["key"] in keys:
                self.problem(f"{place}.key", "option_key_twice", name=name)
            keys.add(option["key"])
            if not self.named(f"{place}.name", option.get("name"), TEXT_LENGTH):
                self.problem(f"{place}.name", "needs_name")

    def default(self, at, one, type_, name):
        value, at = one["default"], f"{at}.default"
        if type_ == "date" and isinstance(value, dict) and set(value) == {"rule"}:
            return  # Checked once the names are known.
        right = {
            "text": isinstance(value, str) and len(value) <= TEXT_LENGTH,
            "long_text": isinstance(value, str) and len(value) <= LONG_TEXT_LENGTH,
            "number": _number(value),
            "money": _number(value),
            "date": isinstance(value, dict) and set(value) == {"rule"},
            "yes_no": isinstance(value, bool),
            "choice": value in _option_keys(one),
            # A person is chosen when the template is used.
            "person": value == {"role": "creator"},
        }[type_]
        if not right:
            self.problem(at, "bad_default", name=name)

    def _defaults(self):
        for index, (key, one) in enumerate(self.variables.items()):
            default = one.get("default")
            if one.get("type") == "date" and isinstance(default, dict) and set(default) == {"rule"}:
                yield f"variables.{index}.default.rule", default

    # Numbers of items, cycles and modules

    def numbers(self, items, cycles, modules):
        lists = (("items", items, self.items), ("cycles", cycles, self.cycles), ("modules", modules, None))
        for name, rows, found in lists:
            for index, row in enumerate(rows):
                n = row.get("n")
                if not _whole(n) or n < 1:
                    self.problem(f"{name}.{index}.n", "needs_number")
                elif n in (found if found is not None else self.modules):
                    self.problem(f"{name}.{index}.n", "number_twice", n=n)
                elif found is not None:
                    found[n] = row
                else:
                    self.modules.add(n)

    # Cycles, modules and the project

    def places(self, cycles, modules, project):
        if self.kind == "cycle" and len(cycles) != 1:
            self.problem("cycles", "one_cycle")
        elif self.kind == "work_item" and cycles:
            self.problem("cycles", "no_cycles_here")
        elif self.kind == "project" and len(cycles) > MOST["cycles"]:
            self.problem("cycles", "too_many", limit=MOST["cycles"])
        if self.kind != "project" and modules:
            self.problem("modules", "no_modules_here")
        elif len(modules) > MOST["modules"]:
            self.problem("modules", "too_many", limit=MOST["modules"])
        for index, cycle in enumerate(cycles):
            at = f"cycles.{index}"
            self.text(f"{at}.name", cycle.get("name"), TEXT_LENGTH, needed=True)
            self.text(f"{at}.description", cycle.get("description"), LONG_TEXT_LENGTH)
            for part in ("start", "end"):
                if cycle.get(part) is not None:
                    self.rule(f"{at}.{part}", cycle[part])
        for index, module in enumerate(modules):
            at = f"modules.{index}"
            self.text(f"{at}.name", module.get("name"), TEXT_LENGTH, needed=True)
            self.text(f"{at}.description", module.get("description"), LONG_TEXT_LENGTH)
            for part in ("start", "due"):
                if module.get(part) is not None:
                    self.rule(f"{at}.{part}", module[part])
            if module.get("status") is not None and module["status"] not in MODULE_STATUSES:
                self.problem(f"{at}.status", "unreadable")
            if module.get("lead") is not None:
                self.person(f"{at}.lead", module["lead"])
        if self.kind == "project":
            self.project(project)
        elif project is not None:
            self.problem("project", "no_project_here")

    def project(self, project):
        if not isinstance(project, dict):
            self.problem("project", "needs_project")
            return
        self.text("project.name", project.get("name"), TEXT_LENGTH, needed=True)
        self.text("project.description", project.get("description"), LONG_TEXT_LENGTH)
        if project.get("kind", "project") not in ("project", "list"):
            self.problem("project.kind", "unreadable")
        if "fields" in project or "types" in project:
            from projectzero.proj.tpl.project_part import valid_definitions

            if not valid_definitions(project):
                self.problem("project.fields", "unreadable")
        if project.get("lead") is not None:
            self.person("project.lead", project["lead"])
        features = project.get("features", {})
        if not isinstance(features, dict) or any(
            key not in FEATURES or not isinstance(value, bool) for key, value in features.items()
        ):
            self.problem("project.features", "unreadable")
        for name in ("states", "labels", "views"):
            rows = project.get(name, [])
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                self.problem(f"project.{name}", "unreadable")
                continue
            if len(rows) > MOST[name]:
                self.problem(f"project.{name}", "too_many", limit=MOST[name])
            for index, row in enumerate(rows):
                at = f"project.{name}.{index}"
                self.text(f"{at}.name", row.get("name"), TEXT_LENGTH, needed=True)
                if name in ("states", "labels") and "name_ar" in row:
                    self.text(f"{at}.name_ar", row["name_ar"], TEXT_LENGTH)
                if name == "states" and row.get("group") not in kinds.STATUS_GROUPS:
                    self.problem(f"{at}.group", "bad_state")
                if row.get("color") is not None and not _matches(COLOR, row["color"]):
                    self.problem(f"{at}.color", "bad_color")
        states = project.get("states")
        if isinstance(states, list) and states and all(isinstance(row, dict) for row in states):
            if sum(row.get("default") is True for row in states) != 1 or any(
                not isinstance(row.get("default", False), bool) for row in states
            ):
                self.problem("project.states", "bad_state")
            for item in self.items.values():
                state = item.get("state")
                if (
                    isinstance(state, dict)
                    and state.get("group")
                    and not any(row.get("group") == state["group"] for row in states)
                ):
                    self.problem("project.states", "bad_state")
        status_set = project.get("status_set")
        if status_set is not None and not isinstance(status_set, dict):
            self.problem("project.status_set", "unreadable")
        elif status_set is not None:
            self.text("project.status_set.name", status_set.get("name"), TEXT_LENGTH, needed=True)

    # Work items

    def items_(self, rows):
        if len(rows) > MOST_ITEMS:
            self.problem("items", "too_many_items", limit=MOST_ITEMS)
        for index, item in enumerate(rows):
            at = f"items.{index}"
            n = item.get("n")
            parent = item.get("parent")
            if parent is not None and parent not in self.items:
                self.problem(f"{at}.parent", "unknown_item", n=parent)
            elif parent is not None and self.level(n) > MOST_LEVELS:
                self.problem(f"{at}.parent", "too_many_levels", limit=MOST_LEVELS)
            self.text(f"{at}.title", item.get("title"), TITLE_LENGTH, needed=True, in_title=True)
            self.text(f"{at}.description_html", item.get("description_html"), DESCRIPTION_LENGTH)
            if item.get("state") is not None:
                self.state(f"{at}.state", item["state"])
            if (team := item.get("team")) is not None and (
                not isinstance(team, dict)
                or not isinstance(team.get("name"), str)
                or not team["name"].strip()
                or len(team["name"]) > 255
            ):
                self.problem(f"{at}.team", "unreadable")
            minutes = item.get("effort")
            if minutes is not None and (type(minutes) is not int or not 0 < minutes <= effort.MOST_MINUTES):
                self.problem(f"{at}.effort", "unreadable")
            if item.get("priority") is not None:
                self.priority(f"{at}.priority", item["priority"])
            for place, person in _each(item, "assignees"):
                self.person(f"{at}.assignees.{place}", person)
            for place, label in _each(item, "labels"):
                self.label(f"{at}.labels.{place}", label)
            for part in ("start", "due"):
                if item.get(part) is not None:
                    self.rule(f"{at}.{part}", item[part])
            if item.get("estimate") is not None and not (
                isinstance(item["estimate"], dict) and isinstance(item["estimate"].get("value"), str)
            ):
                self.problem(f"{at}.estimate", "unreadable")
            if item.get("type") is not None:
                self.type(f"{at}.type", item["type"])
            if item.get("fields"):
                self.fields(f"{at}.fields", item["fields"])
            if item.get("only_when") is not None:
                self.only_when(f"{at}.only_when", item["only_when"])
            if item.get("cycle") is not None and item["cycle"] not in self.cycles:
                self.problem(f"{at}.cycle", "unknown_cycle", n=item["cycle"])
            for place, module in _each(item, "modules"):
                if module not in self.modules:
                    self.problem(f"{at}.modules.{place}", "unknown_module", n=module)

    def level(self, n):
        """How deep a work item is, its own level counted, or more than the most when its parents go round."""
        level, seen = 1, {n}
        while (parent := self.items.get(n, {}).get("parent")) is not None:
            if parent in seen or parent not in self.items:
                return MOST_LEVELS + 1 if parent in seen else level
            seen.add(parent)
            level, n = level + 1, parent
        return level

    def state(self, at, state):
        if not isinstance(state, dict) or not (state.get("name") or state.get("group")):
            self.problem(at, "bad_state")
        elif state.get("group") is not None and state["group"] not in kinds.STATUS_GROUPS:
            self.problem(at, "bad_state")
        elif state.get("name") is not None and not isinstance(state["name"], str):
            self.problem(at, "bad_state")

    def priority(self, at, priority):
        if isinstance(priority, dict):
            self.variable(at, priority, ("choice",))
        elif priority not in kinds.PRIORITIES:
            self.problem(at, "bad_priority")

    def person(self, at, person):
        if not isinstance(person, dict) or len(person) != 1:
            self.problem(at, "bad_person")
        elif "var" in person:
            self.variable(at, person, ("person",))
        elif "user" in person:
            if not _uuid(person["user"]):
                self.problem(at, "bad_person")
        elif person.get("role") != "creator":
            self.problem(at, "bad_person")

    def label(self, at, label):
        if not isinstance(label, dict):
            self.problem(at, "bad_label")
        elif "var" in label:
            one = self.variable(at, label, ("choice", "yes_no"))
            if one is not None and one.get("type") == "yes_no":
                self.text(f"{at}.name", label.get("name"), TEXT_LENGTH, needed=True)
        else:
            self.text(f"{at}.name", label.get("name"), TEXT_LENGTH, needed=True)
            if label.get("name_ar") is not None:
                self.text(f"{at}.name_ar", label["name_ar"], TEXT_LENGTH)
            if label.get("color") is not None and not _matches(COLOR, label["color"]):
                self.problem(f"{at}.color", "bad_color")

    def type(self, at, type_):
        if not isinstance(type_, dict):
            self.problem(at, "unreadable")
        elif "key" in type_:
            if not isinstance(type_["key"], str):
                self.problem(at, "unreadable")
        elif not isinstance(type_.get("name"), str):
            self.problem(at, "unreadable")

    def fields(self, at, values):
        """Which values fit which field is checked when the template is used, in the project's fields."""
        if not isinstance(values, dict):
            self.problem(at, "unreadable")
            return
        for id, value in values.items():
            place = f"{at}.{id}"
            if not _uuid(id):
                self.problem(place, "unreadable")
            elif isinstance(value, dict) and set(value).intersection({"value", "var", "rule"}) and len(value) != 1:
                self.problem(place, "unreadable")
            elif isinstance(value, dict) and "var" in value:
                self.variable(place, value, VARIABLE_TYPES)
            elif isinstance(value, dict) and "rule" in value:
                self.rule(f"{place}.rule", value["rule"], any_type=True)

    def only_when(self, at, condition):
        if not isinstance(condition, dict) or set(condition) != {"var", "is"}:
            self.problem(at, "unreadable")
            return
        one = self.variable(at, condition, ("yes_no", "choice"))
        if one is None:
            return
        wanted = condition["is"]
        if one.get("type") == "yes_no" and not isinstance(wanted, bool):
            self.problem(f"{at}.is", "unknown_option", name=_label(one))
        elif one.get("type") == "choice" and one.get("options") is not None and wanted not in _option_keys(one):
            self.problem(f"{at}.is", "unknown_option", name=_label(one))

    def variable(self, at, value, types):
        """The variable a value names, if it is of one of these types."""
        key = value.get("var")
        one = self.variables.get(key) if isinstance(key, str) else None
        if one is None:
            self.problem(at, "unknown_variable", name=key if isinstance(key, str) else "")
            return None
        if one.get("type") not in types:
            self.problem(at, "wrong_variable", name=_label(one))
            return None
        return one

    # Links between work items

    def links(self, rows):
        seen = set()
        for index, link in enumerate(rows):
            at = f"links.{index}"
            ends = (link.get("from"), link.get("to"))
            if missing := [end for end in ends if end not in self.items]:
                self.problem(at, "unknown_item", n=missing[0])
                continue
            if ends[0] == ends[1]:
                self.problem(at, "link_to_itself", n=ends[0])
            elif ends in seen or (link.get("type") == "relates_to" and ends[::-1] in seen):
                self.problem(at, "link_twice", first=ends[0], second=ends[1])
            seen.add(ends)
            if link.get("type") not in LINK_TYPES:
                self.problem(f"{at}.type", "unreadable")
            lag = link.get("lag_days", 0)
            if not _whole(lag) or not -365 <= lag <= 365:
                self.problem(f"{at}.lag_days", "bad_lag", limit=365)

    # Texts and rules

    def named(self, at, names, most):
        """Whether a name in both languages has at least one of them, each within `most` characters."""
        if not isinstance(names, dict) or not all(isinstance(names.get(locale, ""), str) for locale in ("en", "ar")):
            return False
        if any(len(names.get(locale, "")) > most for locale in ("en", "ar")):
            self.problem(at, "too_long", limit=most)
        return bool(names.get("en", "").strip() or names.get("ar", "").strip())

    def text(self, at, value, most, *, needed=False, in_title=False):
        if value is None or value == "":
            if needed:
                self.problem(at, "needs_text")
            return
        if not isinstance(value, str):
            self.problem(at, "unreadable")
            return
        if len(value) > most:
            self.problem(at, "too_long", limit=most)
            return
        for inside in re.findall(IN_TEXT, value):
            self.in_text(at, inside.strip(), in_title)

    def in_text(self, at, inside, in_title):
        """What a text may hold in double braces: a variable, or a date of a work item or cycle of the template."""
        if match := re.fullmatch(ITEM_DATE, inside):
            if int(match[1]) not in self.items:
                self.problem(at, "unknown_item", n=int(match[1]))
            return
        if match := re.fullmatch(CYCLE_DATE, inside):
            if int(match[1]) not in self.cycles:
                self.problem(at, "unknown_cycle", n=int(match[1]))
            return
        one = self.variables.get(inside)
        if one is None:
            self.problem(at, "unknown_variable", name=inside)
        elif in_title and one.get("type") == "long_text":
            self.problem(at, "long_text_in_title", name=_label(one))

    def rule(self, at, source, *, only_today=False, any_type=False):
        if not isinstance(source, str):
            self.problem(at, "unreadable")
            return
        checked = check(source, dialect=TEMPLATE, names=self.names)
        for problem in checked.problems:
            if any_type and problem.code == "rule_needs_date":
                continue
            self.problems.append(Problem(at, problem.code, problem.params, (problem.start, problem.end)))
        if checked.ok and only_today and checked.inputs:
            self.problem(at, "default_reads_only_today")

    def loops(self, items, cycles):
        """Dates that are calculated from each other, which no order can give."""
        graph = {}
        for kind, rows, parts in (("item", items, ("start", "due")), ("cycle", cycles, ("start", "end"))):
            for row in rows:
                for part in parts:
                    if isinstance(row.get(part), str):
                        checked = check(row[part], dialect=TEMPLATE, names=self.names)
                        if checked.tree is not None:
                            reads = {_date_of(one) for one in checked.inputs if one.kind != "var"}
                            graph[(kind, row.get("n"), part)] = reads
        told = set()
        for node in sorted(graph, key=str):
            loop = _loop(graph, node)
            if loop and not told & set(loop):
                told |= set(loop)
                numbers = sorted({n for kind, n, _ in loop if kind == "item"})
                names = sorted({n for kind, n, _ in loop if kind == "cycle"})
                name, rows = ("items", items) if node[0] == "item" else ("cycles", cycles)
                index = next(index for index, row in enumerate(rows) if row.get("n") == node[1])
                at = f"{name}.{index}.{node[2]}"
                if not numbers:
                    self.problem(at, "cycle_dates_in_a_loop")
                elif names:
                    self.problem(at, "dates_and_cycle_in_a_loop", items=numbers)
                elif len(numbers) == 1:
                    self.problem(at, "date_from_itself", n=numbers[0])
                else:
                    self.problem(at, "dates_in_a_loop", items=numbers)


def _date_of(read):
    """The node of the graph of dates that a rule's input is: `("item", 3, "due")`, `("cycle", 1, "end")`."""
    name, part = read.id.split(".")
    return ("item", int(name), part) if read.kind == "item" else ("cycle", int(name.removeprefix("cycle")), part)


def _loop(graph, start):
    path, seen, stack = [start], {start}, [iter(sorted(graph.get(start, ()), key=str))]
    while stack:
        for next_node in stack[-1]:
            if next_node == start:
                return list(path)
            if next_node not in seen:
                seen.add(next_node)
                path.append(next_node)
                stack.append(iter(sorted(graph.get(next_node, ()), key=str)))
                break
        else:
            stack.pop()
            path.pop()
    return None


def _each(row, name):
    values = row.get(name) or []
    return enumerate(values) if isinstance(values, list) else []


def _label(one):
    names = one.get("name") if isinstance(one.get("name"), dict) else {}
    return names.get("en") or names.get("ar") or one.get("key", "")


def _option_keys(one):
    return [option.get("key") for option in one.get("options") or [] if isinstance(option, dict)]


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _whole(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _number(value):
    if isinstance(value, bool):
        return False
    try:
        return Decimal(str(value)).is_finite()
    except InvalidOperation:
        return False


def _uuid(value):
    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True
