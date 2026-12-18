# SPDX-License-Identifier: AGPL-3.0-only

"""From a template to a plan (design 11.14, "From a template to a plan").

`Target` reads once what a project offers (its states, labels, types, members, estimate points, fields and cycles), as
seen by the person who uses the template. `plan(content, target, start, answers)` then writes nothing and gives the
`Plan` of one row: the work items, cycles and modules with their dates worked out and their texts filled in, matched to
the project, what was left out and why, and every problem with where it is. The preview, the check of the table, the
call that creates and the job all use it, so what the person saw is what is made.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from types import SimpleNamespace
from typing import NamedTuple

from django.db.models import Q

from orgdesk.core import i18n
from orgdesk.core.permissions import PROJECT, PROJECT_MANAGE
from orgdesk.items import field_access, fields, second_names
from orgdesk.items.field_models import ItemType
from orgdesk.items.formula import Env, check, evaluate, kinds
from orgdesk.items.formula.check import TemplateNames, Variable
from orgdesk.items.formula.deps import in_order
from orgdesk.items.formula.problems import TEMPLATE
from orgdesk.org import access
from orgdesk.org.models import ProjectPlace
from orgdesk.proj.tpl import answers, payload
from plane.db.models import DEFAULT_STATES, Cycle, EstimatePoint, Label, Project, ProjectMember, State, WorkspaceMember
from plane.db.models.estimate import EstimateType
from plane.db.models.user import User

ASSIGNABLE = 15
# Plane has no group for blocked work yet (FR-37.1), so a new project keeps such a state among the started ones.
NEW_GROUPS = {"blocked": "started"}
# Plane's kinds of estimate; the first is Plane's own default.
ESTIMATE_TYPES = tuple(EstimateType.values)


class NewPlace(NamedTuple):
    """Where the new project of a Project template goes: `kind` is project or list."""

    kind: str = "project"
    department_id: object = None
    folder_id: object = None


# What one run may hold (design 11.14, limits).
MOST_ROWS = {"work_item": 100, "cycle": 50, "project": 20}
MOST_ITEMS_IN_A_RUN = 5000


@dataclass
class Plan:
    problems: list = field(default_factory=list)
    left_out: list = field(default_factory=list)
    adds_members: list = field(default_factory=list)
    top: dict | None = None
    items: list = field(default_factory=list)
    cycles: list = field(default_factory=list)
    modules: list = field(default_factory=list)
    links: list = field(default_factory=list)
    project: dict | None = None
    # The answers as they were understood, by key, in the form they are kept in until the row is made.
    answers: dict = field(default_factory=dict)

    @property
    def ok(self):
        return not self.problems

    def counts(self):
        return {
            "items": len(self.items),
            "cycles": len(self.cycles),
            "modules": len(self.modules),
            "links": len(self.links),
        }

    def as_json(self):
        return _json(
            {
                "ok": self.ok,
                "problems": self.problems,
                "left_out": self.left_out,
                "adds_members": self.adds_members,
                "top": self.top,
                "items": self.items,
                "cycles": self.cycles,
                "modules": self.modules,
                "links": self.links,
                "project": self.project,
                "counts": self.counts(),
            }
        )


class Target:
    """An existing project or list that work items or a cycle are made in, or, with `project=None`, the new project of a
    Project template. Read once for all the rows of a run."""

    def __init__(self, person, project=None, *, create_labels=False, locale="en", place=None):
        self.person, self.project, self.locale = person, project, locale
        self.create_labels = create_labels
        self.states, self.labels, self.types, self.members = [], {}, {}, {}
        self.points, self.fields, self.editable, self.cycles = {}, {}, set(), []
        self.is_list = self.manages = False
        self.place = place or NewPlace()
        if project is None:
            # A new project offers the types of its department and those of the whole organization.
            self._types(~Q(key="") | Q(department=self.place.department_id) if self.place.department_id else ~Q(key=""))
            return
        place = ProjectPlace.objects.filter(project=project).first()
        self.is_list = bool(place and place.kind == ProjectPlace.Kind.LIST)
        here = {PROJECT: project.id}
        self.manages = access.can(person.id, PROJECT_MANAGE, here)
        states = list(State.objects.filter(project=project, is_triage=False).order_by("sequence", "created_at"))
        arabic = second_names.read("state", [state.id for state in states])
        self.states = [(state, arabic.get(state.id, "")) for state in states]
        self.labels = {label.name.strip().lower(): label for label in Label.objects.filter(project=project)}
        self._types(Q(project=project) | ~Q(key="") | Q(department=place.department_id if place else None))
        members = ProjectMember.objects.filter(
            project=project, is_active=True, role__gte=ASSIGNABLE, member__is_active=True
        ).select_related("member")
        self.members = {str(row.member_id): row.member.display_name for row in members}
        if project.estimate_id:
            points = EstimatePoint.objects.filter(estimate=project.estimate_id)
            self.points = {point.value.strip().lower(): point for point in points}
        self.fields = field_access.visible_fields(person.id, here)
        self.editable = field_access.editable_ids(person.id, here)
        self.cycles = list(
            Cycle.objects.filter(project=project, start_date__isnull=False, end_date__isnull=False).values(
                "name", "start_date", "end_date"
            )
        )

    def _types(self, where):
        for one in ItemType.objects.filter(where).exclude(category=ItemType.Category.REQUEST):
            for name in (one.key, one.name_en, one.name_ar):
                if name:
                    self.types.setdefault(name.strip().lower(), one)

    def state(self, wanted):
        """The state with that name in either language, else one of the group, with whether it was a fallback."""
        return pick_state(self.states, wanted)

    def state_label(self, state):
        arabic = dict((one.id, name) for one, name in self.states).get(state.id, "")
        return i18n.state_name(state.name, arabic, self.locale)


def pick_state(states, wanted):
    """Of `[(state, Arabic name)]`, the one with that name in either language, else one of the group, with whether it
    was a fallback."""
    name, group = (wanted.get("name") or "").strip().lower(), wanted.get("group")
    for state, arabic in states:
        if name and name in (state.name.strip().lower(), arabic.strip().lower()):
            return state, False
    of_group = [state for state, _ in states if group and state.group == group]
    default = next((state for state, _ in states if state.default), None)
    if default is not None and (not of_group or default in of_group):
        return default, bool(name) or (group is not None and default.group != group)
    if of_group:
        return of_group[0], bool(name)
    return default, True


def new_states(source):
    """The states a new project gets from its template: `[(state, Arabic name)]`, not saved, triage left aside."""
    rows = [
        row for row in source.get("states") or [] if row.get("group") != "triage" and (row.get("name") or "").strip()
    ]
    if not rows:
        rows = [row for row in DEFAULT_STATES if row["group"] != "triage"]
    default = next((row for row in rows if row.get("default")), rows[0])
    return [
        (
            SimpleNamespace(
                id=None,
                name=row["name"].strip(),
                group=NEW_GROUPS.get(row["group"], row["group"]),
                default=row is default,
            ),
            (row.get("name_ar") or "").strip(),
        )
        for row in rows
    ]


def new_estimate(source):
    """The estimate a new project gets from its template, or None: a name, Plane's type and its points, each point
    once, in their order."""
    if not isinstance(source, dict):
        return None
    points, seen = [], set()
    for point in source.get("points") or []:
        value = str(point).strip()[:255]
        if value and value.lower() not in seen:
            seen.add(value.lower())
            points.append(value)
    if not points:
        return None
    kind = source.get("type") if source.get("type") in ESTIMATE_TYPES else ESTIMATE_TYPES[0]
    return {"name": (str(source.get("name") or "").strip() or "Estimate")[:255], "type": kind, "points": points}


@dataclass
class Row:
    """What one row of a run gives: the day it starts and the answers by key."""

    start: date
    answers: dict = field(default_factory=dict)
    # For a Project template: the name, code and lead typed for this row.
    project: dict = field(default_factory=dict)


def people_by_text(workspace_people):
    """A finder for a person typed into a cell: an email address, or a name that exactly one active person has."""
    by_email = {email.lower(): id for id, email, _ in workspace_people}
    names = defaultdict(list)
    for id, _, name in workspace_people:
        if name:
            names[name.strip().lower()].append(id)

    def find(text):
        text = text.lower()
        if text in by_email:
            return by_email[text]
        found = names.get(text, [])
        return found[0] if len(found) == 1 else None

    return find


def taken_twice(plans, locale):
    """Two rows of one run cannot make projects with the same name or code: the later row has the problem."""
    seen = {"name": set(), "identifier": set()}
    for one in plans:
        made = one.project or {}
        for part, code in (("name", "name_taken"), ("identifier", "code_taken")):
            value = (made.get(part) or "").strip().lower()
            if value and value in seen[part]:
                params = {"name": made["name"]} if part == "name" else {"code": made["identifier"]}
                message = i18n.t(f"templates.plan.{code}", locale, **params)
                one.problems.append({"at": f"project.{part}", "code": code, "message": message})
            seen[part].add(value)


def plan(content, target, row, *, today, typed=False, people=None, calendar=None):
    return _Planner(content, target, row, today=today, typed=typed, people=people, calendar=calendar).run()


class _Planner:
    def __init__(self, content, target, row, *, today, typed, people, calendar):
        self.content, self.target, self.row = content, target, row
        self.today, self.typed, self.people, self.calendar = today, typed, people, calendar
        self.locale = target.locale
        self.result = Plan()
        self.variables = {one["key"]: one for one in content.get("variables", [])}
        self.values = {}
        self.dates = {}
        self.names = {}
        # A new list leaves out the cycles and modules of its template.
        self.in_list = False
        self.new_states = None
        self.new_points = {}

    def problem(self, at, code, /, **params):
        params = {key: answers.as_json(value) for key, value in params.items()}
        message = i18n.t(f"templates.plan.{code}", self.locale, **params)
        self.result.problems.append({"at": at, "code": code, "message": message})

    def leave_out(self, at, what, why, /, **params):
        self.result.left_out.append(
            {"at": at, "what": what, "why": i18n.t(f"templates.left_out.{why}", self.locale, **params)}
        )

    def run(self):
        self.answers()
        self.result.answers = {key: answers.as_json(value) for key, value in self.values.items() if value is not None}
        kept = self.conditions()
        self.work_out_dates()
        self.fill(kept)
        self.match()
        return self.result

    # 1. The answers

    def answers(self):
        given = self.row.answers or {}
        for key, variable in self.variables.items():
            name = _label(variable, self.locale)
            try:
                value = answers.clean(variable, given.get(key), typed=self.typed, people=self.people)
            except answers.Wrong:
                self.problem(f"var:{key}", "wrong_answer", name=name)
                continue
            if value is None:
                value = self.default(variable)
            if value is None and variable.get("required"):
                self.problem(f"var:{key}", "needs_answer", name=name)
            self.values[key] = value
        people = {value for key, value in self.values.items() if value and self.variables[key].get("type") == "person"}
        active = set(map(str, User.objects.filter(id__in=people, is_active=True).values_list("id", flat=True)))
        for key, variable in self.variables.items():
            if variable.get("type") == "person" and self.values.get(key) and self.values[key] not in active:
                self.problem(f"var:{key}", "wrong_answer", name=_label(variable, self.locale))
                self.values[key] = None
        if self.target.project is not None:
            for key, variable in self.variables.items():
                person = self.values.get(key)
                if variable.get("type") == "person" and person and person not in self.target.members:
                    self.problem(f"var:{key}", "not_assignable", name=_label(variable, self.locale))

    def default(self, variable):
        default = variable.get("default")
        if default is None:
            return None
        if variable.get("type") == "date":
            rule = default.get("rule") if isinstance(default, dict) else None
            if not isinstance(rule, str):
                return None
            checked = check(rule, dialect=TEMPLATE, names=TemplateNames())
            if not checked.ok:
                return None
            return evaluate(checked.tree, checked.type, self.env()).value
        try:
            return answers.clean(variable, default)
        except answers.Wrong:
            return None

    def env(self):
        variables = {
            key: value
            for key, value in self.values.items()
            if value is not None and self.variables[key].get("type") in payload.RULE_TYPES
        }
        extra = {"calendar": self.calendar} if self.calendar is not None else {}
        return Env(
            today=self.today, dialect=TEMPLATE, start=self.row.start, variables=variables, dates=self.dates, **extra
        )

    # 2. Which work items are made

    def conditions(self):
        """The numbers of the work items that are made: an item whose condition is not met is skipped with its
        sub-items."""
        items = self.content.get("items", [])
        parents = {item["n"]: item.get("parent") for item in items}
        skipped = set()
        for item in items:
            condition = item.get("only_when")
            if condition and not self.met(condition):
                skipped.add(item["n"])

        def gone(n, seen=()):
            parent = parents.get(n)
            return n in skipped or (parent is not None and parent not in seen and gone(parent, (*seen, n)))

        return [item["n"] for item in items if not gone(item["n"])]

    def met(self, condition):
        value = self.values.get(condition.get("var"))
        if self.variables.get(condition.get("var"), {}).get("type") == "yes_no":
            value = bool(value)
        return value == condition.get("is")

    # 3. Dates

    def names_for_rules(self):
        return TemplateNames(
            [
                Variable(key, key, payload.RULE_TYPES.get(variable.get("type")))
                for key, variable in self.variables.items()
            ],
            items=[item["n"] for item in self.content.get("items", [])],
            cycles=[f"cycle{cycle['n']}" for cycle in self.content.get("cycles", [])],
        )

    def work_out_dates(self):
        """Every date of every work item and cycle, skipped ones too, since a rule may name one."""
        names = self.names_for_rules()
        rules, graph = {}, {}
        for kind, rows, parts in (
            ("item", self.content.get("items", []), ("start", "due")),
            ("cycle", self.content.get("cycles", []), ("start", "end")),
        ):
            for row in rows:
                for part in parts:
                    if isinstance(row.get(part), str) and row[part].strip():
                        checked = check(row[part], dialect=TEMPLATE, names=names)
                        key = (kind, f"{row['n']}.{part}" if kind == "item" else f"cycle{row['n']}.{part}")
                        rules[key] = checked
                        graph[key] = {(read.kind, read.id) for read in checked.inputs if read.kind != "var"}
        for key in in_order(graph):
            checked = rules[key]
            at = f"item:{key[1]}" if key[0] == "item" else f"cycle:{key[1].removeprefix('cycle')}"
            if not checked.ok:
                self.problem(at, "rule_problem")
                continue
            found = evaluate(checked.tree, checked.type, self.env())
            if found.value is not None:
                self.dates[key] = found.value
            elif found.error not in ("", "empty"):
                self.problem(at, "date_failed")
        self.module_dates = {}
        for module in self.content.get("modules", []):
            for part in ("start", "due"):
                if isinstance(module.get(part), str) and module[part].strip():
                    checked = check(module[part], dialect=TEMPLATE, names=names)
                    if checked.ok and (value := evaluate(checked.tree, checked.type, self.env()).value):
                        self.module_dates[(module["n"], part)] = value

    def date_of(self, kind, n, part):
        key = ("item", f"{n}.{part}") if kind == "item" else ("cycle", f"cycle{n}.{part}")
        return self.dates.get(key)

    # 4. Texts

    def read_inside(self, inside):
        if inside in self.variables:
            variable = self.variables[inside]
            return answers.shown(variable, self.values.get(inside), self.locale, self.person_name)
        if inside.startswith("#") and "." in inside:
            n, part = inside[1:].split(".", 1)
            value = self.dates.get(("item", f"{n}.{part}"))
        elif "." in inside:
            value = self.dates.get(("cycle", inside))
        else:
            value = None
        return answers.day(value, self.locale) if value else ""

    def person_name(self, id):
        if id in self.target.members:
            return self.target.members[id]
        if not hasattr(self, "_names"):
            self._names = {}
        if id not in self._names:
            self._names[id] = User.objects.filter(id=id).values_list("display_name", flat=True).first() or ""
        return self._names[id]

    def text(self, value, *, html=False):
        return answers.filled(value or "", self.read_inside, html=html)

    def fill(self, kept):
        items = {item["n"]: item for item in self.content.get("items", [])}
        made = set(kept)
        for n in kept:
            item = items[n]
            title = self.text(item.get("title"))
            if len(title) > payload.TITLE_LENGTH:
                self.problem(f"item:{n}.title", "title_too_long", limit=payload.TITLE_LENGTH)
            start, due = self.date_of("item", n, "start"), self.date_of("item", n, "due")
            if start and due and start > due:
                self.problem(f"item:{n}.start", "starts_after_due")
            self.result.items.append(
                {
                    "n": n,
                    "parent": item.get("parent"),
                    "title": title,
                    "description_html": self.text(item.get("description_html"), html=True),
                    "start": start,
                    "due": due,
                    "priority": self.priority(item.get("priority")),
                    "_item": item,
                }
            )
        for link in self.content.get("links", []):
            if link.get("from") in made and link.get("to") in made:
                self.result.links.append(
                    {"from": link["from"], "to": link["to"], "type": link["type"], "lag_days": link.get("lag_days", 0)}
                )
        for cycle in self.content.get("cycles", []):
            start, end = self.date_of("cycle", cycle["n"], "start"), self.date_of("cycle", cycle["n"], "end")
            if start and end and start > end:
                self.problem(f"cycle:{cycle['n']}.start", "starts_after_due")
            self.result.cycles.append(
                {
                    "n": cycle["n"],
                    "name": self.text(cycle.get("name")),
                    "description": self.text(cycle.get("description")),
                    "start": start,
                    "end": end,
                }
            )
        for module in self.content.get("modules", []):
            self.result.modules.append(
                {
                    "n": module["n"],
                    "name": self.text(module.get("name")),
                    "description": self.text(module.get("description")),
                    "start": self.module_dates.get((module["n"], "start")),
                    "due": self.module_dates.get((module["n"], "due")),
                    "status": module.get("status") or "backlog",
                    "lead": self.person_of(module.get("lead")),
                }
            )

    def priority(self, wanted):
        if isinstance(wanted, dict):
            value = self.values.get(wanted.get("var"))
            return value if value in kinds.PRIORITIES else "none"
        return wanted or "none"

    # 5. The target

    def match(self):
        target, kind = self.target, self.content.get("kind")
        if target.project is not None and target.is_list and self.result.cycles:
            self.problem("start", "no_cycles_in_a_list")
        if target.project is not None:
            self.overlaps()
        else:
            self.new_project()
        for item in self.result.items:
            source = item.pop("_item")
            at = f"item:{item['n']}"
            item["type"] = self.type_of(at, source.get("type"))
            item["state"] = self.state_of(at, source.get("state"))
            item["assignees"] = self.assignees(at, source.get("assignees") or [])
            item["labels"] = self.labels(at, source.get("labels") or [])
            item["estimate"] = self.estimate(at, source.get("estimate"))
            item["fields"] = self.custom_fields(at, source.get("fields") or {})
            item["cycle"] = None if self.in_list else source.get("cycle")
            item["modules"] = [] if self.in_list else source.get("modules") or []
        for module in self.result.modules:
            lead = module["lead"]
            if lead and target.project is not None and lead not in target.members:
                self.leave_out(f"module:{module['n']}.lead", self.person_name(lead), "not_a_member")
                module["lead"] = None
        self.result.top = self.top(kind)

    def overlaps(self):
        for cycle in self.result.cycles:
            if not (cycle["start"] and cycle["end"]):
                continue
            start, end = (datetime.combine(cycle[part], time.min) for part in ("start", "end"))
            for other in self.target.cycles:
                if other["start_date"].replace(tzinfo=None) <= end and other["end_date"].replace(tzinfo=None) >= start:
                    self.problem(f"cycle:{cycle['n']}.start", "cycle_overlaps", name=other["name"])
                    break

    def new_project(self):
        """The project of a Project template, from the template and from what was typed for this row."""
        source, typed = self.content.get("project") or {}, self.row.project or {}
        name = (typed.get("name") or self.text(source.get("name"))).strip()
        identifier = (typed.get("identifier") or "").strip().upper()
        if not name:
            self.problem("project.name", "needs_project_name")
        elif Project.objects.filter(name=name).exists():
            self.problem("project.name", "name_taken", name=name)
        if not identifier:
            self.problem("project.identifier", "needs_project_code")
        elif Project.objects.filter(identifier=identifier).exists():
            self.problem("project.identifier", "code_taken", code=identifier)
        lead = typed.get("lead") or self.person_of(source.get("lead"))
        lead = str(lead) if lead else None
        if lead and not WorkspaceMember.objects.filter(member_id=lead, is_active=True, member__is_active=True).exists():
            if typed.get("lead"):
                self.problem("project.lead", "lead_unavailable")
            else:
                self.leave_out("project.lead", self.person_name(lead), "lead_unavailable")
            lead = None
        kind = self.target.place.kind
        if kind == ProjectPlace.Kind.LIST:
            # A list holds no cycles and no modules (FR-24.66).
            for part in ("cycles", "modules"):
                for one in getattr(self.result, part):
                    self.leave_out(f"{part[:-1]}:{one['n']}", one["name"], "not_in_a_list")
                setattr(self.result, part, [])
            self.in_list = True
        self.result.project = {
            "name": name,
            "identifier": identifier,
            "description": self.text(source.get("description")),
            "kind": kind,
            "lead": lead,
            "features": source.get("features") or {},
            "states": source.get("states") or [],
            "labels": source.get("labels") or [],
            "views": source.get("views") or [],
            "estimate": new_estimate(source.get("estimate")),
        }
        # The new project's estimate gives the points that its work items may take.
        points = (self.result.project["estimate"] or {}).get("points", [])
        self.new_points = {value.lower(): SimpleNamespace(id=None, value=value) for value in points}
        people = {lead} if lead else set()
        for variable_key, variable in self.variables.items():
            if variable.get("type") == "person" and self.values.get(variable_key):
                people.add(self.values[variable_key])
        people.discard(str(self.target.person.id))
        self.result.adds_members = [{"id": id, "display_name": self.person_name(id)} for id in sorted(people)]

    def person_of(self, wanted):
        if not isinstance(wanted, dict):
            return None
        if "var" in wanted:
            return self.values.get(wanted["var"])
        if wanted.get("role") == "creator":
            return str(self.target.person.id)
        return wanted.get("user")

    def type_of(self, at, wanted):
        if not wanted:
            return None
        key = (wanted.get("key") or wanted.get("name") or "").strip().lower()
        found = self.target.types.get(key)
        if found is None:
            self.problem(f"{at}.type", "type_missing", name=wanted.get("key") or wanted.get("name") or "")
            return None
        return {"id": str(found.issue_type_id), "name": i18n.label(found.name_en, found.name_ar, self.locale)}

    def state_of(self, at, wanted):
        if self.target.project is None:
            if self.new_states is None:
                self.new_states = new_states(self.content.get("project") or {})
            states = self.new_states
            state, fallback = pick_state(states, wanted or {})
            arabic = next(name for one, name in states if one is state)
            label = i18n.state_name(state.name, arabic, self.locale)
        else:
            state, fallback = self.target.state(wanted or {})
            if state is None:
                return None
            label = self.target.state_label(state)
        if fallback and wanted:
            asked = wanted.get("name") or wanted.get("group")
            self.leave_out(f"{at}.state", asked, "state_missing", used=label)
        return {"id": state.id and str(state.id), "name": label, "group": state.group}

    def assignees(self, at, wanted):
        found = []
        for one in wanted:
            id = self.person_of(one)
            if not id:
                continue
            if self.target.project is not None and id not in self.target.members:
                # A person chosen for a variable is a problem at the variable; one set by name is left out.
                if "var" not in one:
                    self.leave_out(f"{at}.assignees", self.person_name(id), "not_a_member")
                continue
            if id not in {person["id"] for person in found}:
                found.append({"id": id, "display_name": self.person_name(id)})
        return found

    def labels(self, at, wanted):
        found = []
        for one in wanted:
            name = self.label_name(one)
            if not name:
                continue
            label = self.target.labels.get(name.strip().lower()) if self.target.project is not None else None
            if label is not None:
                found.append({"id": str(label.id), "name": label.name, "create": False})
            elif self.target.project is None or (self.target.create_labels and self.target.manages):
                found.append({"id": None, "name": name, "color": one.get("color") or "", "create": True})
            else:
                self.leave_out(f"{at}.labels", name, "label_missing")
        return found

    def label_name(self, wanted):
        if "var" not in wanted:
            return wanted.get("name")
        variable = self.variables.get(wanted["var"], {})
        value = self.values.get(wanted["var"])
        if variable.get("type") == "yes_no":
            return wanted.get("name") if value else None
        return answers.shown(variable, value, self.locale, self.person_name) if value else None

    def estimate(self, at, wanted):
        if not wanted:
            return None
        value = str(wanted.get("value", "")).strip()
        points = self.target.points if self.target.project is not None else self.new_points
        point = points.get(value.lower())
        if point is None:
            self.leave_out(f"{at}.estimate", value, "estimate_missing")
            return None
        return {"id": point.id and str(point.id), "value": point.value}

    def custom_fields(self, at, wanted):
        found = {}
        for id, raw in wanted.items():
            known = self.target.fields.get(id)
            if known is None or id not in self.target.editable:
                # A field the person may not see or change is never named.
                self.leave_out(f"{at}.fields", "", "field_unavailable")
                continue
            if isinstance(raw, dict) and "var" in raw:
                raw = answers.as_json(self.values.get(raw["var"]))
            elif isinstance(raw, dict) and "rule" in raw:
                checked = check(raw["rule"], dialect=TEMPLATE, names=self.names_for_rules())
                type_ = checked.type or (kinds.Type.parse(checked.tree["t"]) if checked.tree else None)
                value = evaluate(checked.tree, type_, self.env()).value if type_ else None
                raw = answers.as_json(value)
            options = [option.id for option in known.options.all() if not option.archived]
            try:
                found[id] = answers.as_json(fields.clean(known.type, raw, options, known.config))
            except fields.Bad:
                self.problem(
                    f"{at}.fields", "wrong_field_value", name=i18n.label(known.name_en, known.name_ar, self.locale)
                )
        return found

    def top(self, kind):
        if kind == "cycle" and self.result.cycles:
            cycle = self.result.cycles[0]
            return {"kind": "cycle", "title": cycle["name"], "start": cycle["start"], "due": cycle["end"]}
        if kind == "project" and self.result.project:
            starts = [item["start"] for item in self.result.items if item["start"]]
            dues = [item["due"] for item in self.result.items if item["due"]]
            return {
                "kind": "project",
                "title": self.result.project["name"],
                "start": min(starts) if starts else None,
                "due": max(dues) if dues else None,
            }
        first = next((item for item in self.result.items if item["parent"] is None), None)
        return first and {"kind": "work_item", "title": first["title"], "start": first["start"], "due": first["due"]}


def _json(value):
    if isinstance(value, dict):
        return {key: _json(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [_json(inner) for inner in value]
    return answers.as_json(value)


def _label(variable, locale):
    names = variable.get("name") if isinstance(variable.get("name"), dict) else {}
    return i18n.label(names.get("en", ""), names.get("ar", ""), locale) or variable.get("key", "")
