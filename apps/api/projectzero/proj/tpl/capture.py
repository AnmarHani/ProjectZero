# SPDX-License-Identifier: AGPL-3.0-only

"""Saving a work item, a cycle or a project as a template ("Saving something as a
template").

What is read is read through the eyes of the person saving: the items they may open and the fields they may see. Then
the table of the design is applied, whatever the options say. People are never kept by name: an assignee is left out,
or becomes a person variable with the option `people_as_variables`. Values of fields with a role restriction, and of
person, file and relation fields, are left out with no option. A relation stays when both its ends are saved. Dates
become distances from the earliest start date among what is saved. Comments, files, links, history and item numbers
are never read. The answer counts what was read and left out.

A project keeps its states, labels, estimate, modules, cycles, views and feature switches. Its members, client,
budget, rates, time entries, intake items, pages, archived and draft items are not read; the lead and the leads of
modules are left out or become person variables. A view keeps its name, filters and display, but a filter that names
something by its ID (a person, or a state or label of this project) is cleared.
"""

import re
from collections import Counter

from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import audit, i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.items import field_access, second_names, status_sets, values, view_sharing
from projectzero.items.effort_models import Effort
from projectzero.items.field_models import FieldRole, ItemType
from projectzero.items.formula import kinds
from projectzero.items.team_work_models import TeamWork
from projectzero.org import access
from projectzero.org.models import ProjectPlace
from projectzero.proj.template_models import Template, TemplateVersion
from projectzero.proj.tpl import payload as payloads
from projectzero.proj.tpl import project_part, views
from plane.db.models import (
    Cycle,
    CycleIssue,
    EstimatePoint,
    Issue,
    IssueAssignee,
    IssueLabel,
    IssueRelation,
    IssueView,
    Label,
    Module,
    ModuleIssue,
    Project,
    ProjectMember,
    State,
)

audit.register_action("template.saved_from", "template", keys=("source_kind", "items"))

# What a saved template never holds a value of. A formula's value is worked out again where it is used.
NOT_KEPT_TYPES = ("person", "people", "department", "file", "files", "relation")
WORKED_OUT = "formula"
# Plane's relation -> the link of a template, and whether Plane's `issue` is the link's `to`. The other relations
# (duplicate, implemented_by) say something of two items that a new pair is not.
LINKS = {
    "blocked_by": ("FS", True),
    "start_before": ("SS", False),
    "finish_before": ("FF", False),
    "relates_to": ("relates_to", False),
}
# What a description holds that a template does not: a mention names a person, a picture and a file are the
# source's, an embedded work item has a number.
IN_DESCRIPTIONS = {
    "mention-component": "mentions",
    "image-component": "pictures",
    "img": "pictures",
    "issue-embed-component": "embedded_items",
    "attachment-component": "files",
}
_TAGS = "|".join(re.escape(tag) for tag in IN_DESCRIPTIONS)
# A tag that closes itself, or one with what is inside it up to its own closing tag.
IN_DESCRIPTION = re.compile(rf"<({_TAGS})\b[^>]*?(?:/>|>(?:(?:(?!<\1\b).)*?</\1\s*>)?)", re.S | re.I)
# What looks like a variable in a title or a description stays as typed: a space goes between the two braces.
BRACES = re.compile(r"\{\{")
# Plane's switch of a project for each feature of a template.
FEATURES = {
    "cycles": "cycle_view",
    "modules": "module_view",
    "views": "issue_views_view",
    "pages": "page_view",
    "intake": "intake_view",
    "time_tracking": "is_time_tracking_enabled",
}
# The order of the list of what was left out.
LEFT_OUT = (
    "assignees",
    "private_teams",
    "leads",
    "members",
    "mentions",
    "pictures",
    "embedded_items",
    "files",
    "relations",
    "restricted_values",
    "people_files_relations",
    "deeper_items",
    "view_filters",
    "over_limits",
)


def from_source(user_id, kind, id, *, people_as_variables=False):
    """`(content, left_out, project, title)` for a work item and its sub-items, a cycle and its work items, or a
    project with what it holds.

    A source the person cannot open does not exist for them (404); one they may open but not add work items next to,
    or a project they do not manage, is refused (403).
    """
    if kind == Template.Kind.PROJECT:
        return from_project(user_id, id, people_as_variables)
    left_out = Counter()
    if kind == Template.Kind.WORK_ITEM:
        top = _items().filter(id=id).select_related("project").first()
        if top is None or not access.visible_issue_ids(user_id, [id]):
            raise NotFound()
        project, cycle, title = top.project, None, top.name
    else:
        cycle = Cycle.objects.filter(id=id, project__in=access.readable(user_id)[0]).select_related("project").first()
        if cycle is None:
            raise NotFound()
        project, title = cycle.project, cycle.name
    if not access.can(user_id, PROJECT_ITEMS_WRITE, {PROJECT: project.id}):
        # Without the project's name: emergency access opens one item and nothing else of its project.
        raise Refused("cannot_save_as_template", message_key="templates.cannot_save_as_template")
    items = _with_sub_items(user_id, top, left_out) if cycle is None else _in_cycle(user_id, cycle)
    if len(items) > payloads.MOST_ITEMS:
        raise Invalid("too_many_items", {"limit": payloads.MOST_ITEMS}, message_key="templates.too_many_to_save")
    content = _Writer(user_id, project, items, [cycle] if cycle else [], people_as_variables, left_out).write(kind)
    return content, left_out, project, title


def from_project(user_id, id, people_as_variables=False):
    project = Project.objects.filter(id=id, id__in=access.readable(user_id)[0]).first()
    if project is None:
        raise NotFound()
    if not access.can(user_id, PROJECT_MANAGE, {PROJECT: project.id}):
        raise Refused("cannot_save_as_template", message_key="templates.cannot_save_as_template")
    left_out = Counter()
    items = _in_project(user_id, project, left_out)
    if len(items) > payloads.MOST_ITEMS:
        raise Invalid("too_many_items", {"limit": payloads.MOST_ITEMS}, message_key="templates.too_many_to_save")
    place = ProjectPlace.objects.filter(project=project).first()
    kind = place.kind if place else ProjectPlace.Kind.PROJECT
    cycles, modules = [], []
    if kind == ProjectPlace.Kind.PROJECT:
        # A list holds no cycles and no modules.
        cycles = _first(Cycle.objects.filter(project=project, archived_at=None), "cycles", left_out, "start_date")
        modules = _first(Module.objects.filter(project=project, archived_at=None), "modules", left_out, "sort_order")
    writer = _Writer(user_id, project, items, cycles, people_as_variables, left_out, modules=modules)
    content = writer.write(Template.Kind.PROJECT, kind_of_project=kind)
    others = ProjectMember.objects.filter(project=project, is_active=True, member__is_active=True, member__is_bot=False)
    left_out["members"] += others.exclude(member_id=user_id).count()
    return content, left_out, project, project.name


def _first(rows, name, left_out, order):
    """The first rows up to the most a template holds; the others are counted as over the limits."""
    left_out["over_limits"] += max(rows.count() - payloads.MOST[name], 0)
    return list(rows.order_by(order, "created_at")[: payloads.MOST[name]])


def _in_project(user_id, project, left_out):
    """The work items of the project that the person may open, parents first, as deep as a template goes. A sub-item
    whose parent they may not open starts a tree of its own. Archived and draft items are not read."""
    ids = list(Issue.issue_objects.filter(project=project).values_list("id", flat=True))
    seen = access.visible_issue_ids(user_id, ids) if ids else set()
    items = list(_items().filter(id__in=seen).order_by("sort_order", "created_at"))
    parent = {item.id: item.parent_id for item in items}
    depth = {}

    def level(id):
        if id not in depth:
            above = parent[id]
            depth[id] = 1 if above not in parent else level(above) + 1
        return depth[id]

    for item in items:
        # Iteratively from the top, so that a deep tree does not go past Python's limit of calls.
        chain = [item.id]
        while parent[chain[-1]] in parent and parent[chain[-1]] not in depth:
            chain.append(parent[chain[-1]])
        for one in reversed(chain):
            level(one)
    kept = [item for item in items if depth[item.id] <= payloads.MOST_LEVELS]
    left_out["deeper_items"] += len(items) - len(kept)
    return _parents_first(kept)


def as_list(left_out, locale):
    """What was left out, with counts, in the order of the dialog."""
    return [
        {
            "what": what,
            "count": left_out[what],
            "label": i18n.t(
                f"templates.saved_without.{what}", locale, count=left_out[what], levels=payloads.MOST_LEVELS
            ),
        }
        for what in LEFT_OUT
        if left_out[what]
    ]


def _items():
    return Issue.issue_objects.select_related("state__pz_status__status", "estimate_point")


def _with_sub_items(user_id, top, left_out):
    """The work item and the sub-items below it that the person may open, parents first, each level in its order, as
    deep as a template goes. One more than the most is enough to refuse."""
    found, level, depth = [top], [top.id], 1
    while level and len(found) <= payloads.MOST_ITEMS:
        below = list(_items().filter(parent_id__in=level).order_by("sort_order", "created_at")[: payloads.MOST_ITEMS])
        seen = access.visible_issue_ids(user_id, [item.id for item in below]) if below else set()
        below = [item for item in below if item.id in seen]
        if below and depth == payloads.MOST_LEVELS:
            left_out["deeper_items"] += _count_below([item.id for item in below], user_id)
            break
        found += below
        level, depth = [item.id for item in below], depth + 1
    return _parents_first(found)


def _count_below(ids, user_id):
    count, level = 0, ids
    while level and count <= payloads.MOST_ITEMS:
        count += len(level)
        below = list(Issue.issue_objects.filter(parent_id__in=level).values_list("id", flat=True))
        level = list(access.visible_issue_ids(user_id, below)) if below else []
    return count


def _in_cycle(user_id, cycle):
    inside = list(CycleIssue.objects.filter(cycle=cycle).values_list("issue_id", flat=True)[: payloads.MOST_ITEMS + 1])
    seen = access.visible_issue_ids(user_id, inside) if inside else set()
    return _parents_first(list(_items().filter(id__in=seen).order_by("sort_order", "created_at")))


def _parents_first(items):
    """In their order, each sub-item right after its parent's own, so that a parent is made before what is below it."""
    ids = {item.id for item in items}
    below = {}
    for item in items:
        below.setdefault(item.parent_id if item.parent_id in ids else None, []).append(item)
    found, waiting = [], list(reversed(below.get(None, [])))
    while waiting:
        item = waiting.pop()
        found.append(item)
        waiting += reversed(below.get(item.id, []))
    return found


class _Writer:
    def __init__(self, user_id, project, items, cycles, people_as_variables, left_out, *, modules=()):
        self.user_id, self.project, self.items = user_id, project, items
        self.cycles, self.modules = list(cycles), list(modules)
        self.people_as_variables, self.left_out = people_as_variables, left_out
        self.numbers = {item.id: n for n, item in enumerate(items, start=1)}
        self.people = {}
        ids = list(self.numbers)
        cycle_numbers = {cycle.id: n for n, cycle in enumerate(self.cycles, start=1)}
        module_numbers = {module.id: n for n, module in enumerate(self.modules, start=1)}
        self.cycle_of, self.modules_of = {}, {}
        if ids and cycle_numbers:
            for row in CycleIssue.objects.filter(issue_id__in=ids, cycle_id__in=list(cycle_numbers)).order_by(
                "created_at"
            ):
                self.cycle_of.setdefault(row.issue_id, cycle_numbers[row.cycle_id])
        if ids and module_numbers:
            rows = ModuleIssue.objects.filter(issue_id__in=ids, module_id__in=list(module_numbers)).order_by(
                "created_at"
            )
            for row in rows:
                self.modules_of.setdefault(row.issue_id, []).append(module_numbers[row.module_id])
        starts = [item.start_date for item in items if item.start_date]
        days = [day for item in items for day in (item.start_date, item.target_date) if day]
        for start, end in [(one.start_date, one.end_date) for one in self.cycles] + [
            (one.start_date, one.target_date) for one in self.modules
        ]:
            if start:
                starts.append(_day(start))
            days += [_day(day) for day in (start, end) if day]
        # The earliest start date; with none, the earliest date of all, so that the distances between dates stay.
        self.anchor = min(starts or days, default=None)

    def write(self, kind, *, kind_of_project=None):
        content = views.empty_payload(kind)
        ids = list(self.numbers)
        labels, assignees = _labels_of(ids), _assignees_of(ids)
        # A future reader can be outside the source project. Keep the name of a
        # discoverable team, never a private team name, ID or membership list.
        teams = {work.issue_id: work.team for work in TeamWork.objects.filter(issue_id__in=ids).select_related("team")}
        efforts = dict(Effort.objects.filter(issue_id__in=ids).values_list("issue_id", "minutes"))
        self.types = _types_of({item.type_id for item in self.items if item.type_id})
        kept_fields, refused = self._fields()
        stored = values.read(ids, [*kept_fields, *refused]) if ids and (kept_fields or refused) else {}
        content["cycles"] = [self._cycle(cycle, n) for n, cycle in enumerate(self.cycles, start=1)]
        content["modules"] = [self._module(module, n) for n, module in enumerate(self.modules, start=1)]
        if kind == Template.Kind.PROJECT:
            content["project"] = self._project(kind_of_project)
        # A value of a relation field is counted only when the person may open the item it names: otherwise the count
        # would tell of an item that they may not open.
        named = []
        for item in self.items:
            row = self._item(item, labels.get(item.id, []), assignees.get(item.id, []))
            if item.id in efforts:
                row["effort"] = efforts[item.id]
            if team := teams.get(item.id):
                if team.can_ask:
                    row["team"] = {"name": i18n.label(team.name_en, team.name_ar, i18n.current_locale())}
                else:
                    self.left_out["private_teams"] += 1
            for field_id, value in stored.get(item.id, {}).items():
                if field_id in kept_fields:
                    row.setdefault("fields", {})[field_id] = {"value": value}
                elif field_id in self.relation_fields:
                    named.append(value)
                else:
                    self.left_out[refused[field_id]] += 1
            content["items"].append(row)
        if named:
            seen = {str(id) for id in access.visible_issue_ids(self.user_id, list(set(named)))}
            self.left_out["people_files_relations"] += sum(1 for one in named if one in seen)
        content["links"] = self._links(ids)
        content["variables"] = [
            {"key": key, "type": "person", "name": {"en": f"Person {n}", "ar": f"الشخص {n}"}}
            for n, key in enumerate(self.people.values(), start=1)
        ]
        return content

    def _rule(self, day):
        if day is None or self.anchor is None:
            return None
        distance = (_day(day) - self.anchor).days
        if distance == 0:
            return "START"
        return f"START + {distance}" if distance > 0 else f"START - {-distance}"

    def _cycle(self, cycle, n):
        row = {"n": n, "name": _text(cycle.name)[: payloads.TEXT_LENGTH]}
        if cycle.description:
            row["description"] = _text(cycle.description)[: payloads.LONG_TEXT_LENGTH]
        for part, day in (("start", cycle.start_date), ("end", cycle.end_date)):
            if rule := self._rule(day):
                row[part] = rule
        return row

    def _module(self, module, n):
        row = {"n": n, "name": _text(module.name)[: payloads.TEXT_LENGTH]}
        if module.description:
            row["description"] = _text(module.description)[: payloads.LONG_TEXT_LENGTH]
        for part, day in (("start", module.start_date), ("due", module.target_date)):
            if rule := self._rule(day):
                row[part] = rule
        if module.status in payloads.MODULE_STATUSES:
            row["status"] = module.status
        if lead := self._lead(module.lead_id):
            row["lead"] = lead
        return row

    def _lead(self, person_id):
        """A lead becomes a person variable with the option, and is otherwise left out."""
        if person_id is None:
            return None
        if self.people_as_variables:
            return {"var": self._person(str(person_id))}
        self.left_out["leads"] += 1
        return None

    def _project(self, kind):
        project = self.project
        found = {"name": _text(project.name)[: payloads.TEXT_LENGTH], "kind": kind}
        if project.description:
            found["description"] = _text(project.description)[: payloads.LONG_TEXT_LENGTH]
        if lead := self._lead(project.project_lead_id):
            found["lead"] = lead
        found["features"] = {key: bool(getattr(project, name)) for key, name in FEATURES.items()}
        found.update(project_part.capture(project, self.visible))
        found["states"] = self._states()
        found["labels"] = self._labels()
        self.portable_fields.update(option["id"] for field in found["fields"] for option in field["options"])
        found["views"] = self._views()
        if project.estimate_id:
            points = EstimatePoint.objects.filter(estimate_id=project.estimate_id).order_by("key")
            values_ = [point.value[: payloads.TEXT_LENGTH] for point in points]
            estimate = project.estimate
            found["estimate"] = {
                "name": estimate.name[: payloads.TEXT_LENGTH],
                "type": estimate.type,
                "points": values_,
            }
        return found

    def _states(self):
        rows = (
            State.objects.filter(project=self.project, is_triage=False)
            .exclude(group="triage")
            .select_related("pz_status__status")
        )
        states = list(_first(rows, "states", self.left_out, "sequence"))
        arabic = second_names.read("state", [state.id for state in states])
        found = []
        for state in states:
            row = {"name": state.name[: payloads.TEXT_LENGTH], "group": status_sets.group(state)}
            if arabic.get(state.id):
                row["name_ar"] = arabic[state.id][: payloads.TEXT_LENGTH]
            if state.color and re.fullmatch(payloads.COLOR, state.color):
                row["color"] = state.color
            if state.default:
                row["default"] = True
            found.append(row)
        if found and not any(row.get("default") for row in found):
            found[0]["default"] = True
        return found

    def _labels(self):
        labels = _first(Label.objects.filter(project=self.project), "labels", self.left_out, "sort_order")
        arabic = second_names.read("label", [label.id for label in labels])
        found = []
        for label in labels:
            row = {"name": label.name[: payloads.TEXT_LENGTH]}
            if arabic.get(label.id):
                row["name_ar"] = arabic[label.id][: payloads.TEXT_LENGTH]
            if label.color and re.fullmatch(payloads.COLOR, label.color):
                row["color"] = label.color
            found.append(row)
        return found

    def _views(self):
        """The project's views that the person sees: those shared in the project, and their own private ones."""
        mine = view_sharing.visible_to(self.user_id)
        found = []
        for view in _first(IssueView.objects.filter(mine, project=self.project), "views", self.left_out, "sort_order"):
            row = {"name": _text(view.name)[: payloads.TEXT_LENGTH]}
            if view.description:
                row["description"] = _text(view.description)[: payloads.LONG_TEXT_LENGTH]
            for part in ("filters", "rich_filters"):
                if isinstance(getattr(view, part), dict):
                    row[part] = self._without_ids(getattr(view, part))
            for part in ("display_filters", "display_properties"):
                if isinstance(getattr(view, part), dict):
                    row[part] = self._without_ids(getattr(view, part))
            found.append(row)
        return found

    def _without_ids(self, node):
        """A filter, with every condition that names something by its ID taken out and counted. Plane's older filters
        keep the key with no value; a condition in a tree of filters goes."""
        if isinstance(node, list):
            return [one for one in (self._without_ids(one) for one in node) if one]
        if not isinstance(node, dict):
            return node
        kept = {}
        for key, value in node.items():
            if key.lower() in ("and", "or", "not"):
                if inner := self._without_ids(value):
                    kept[key] = inner
            elif any(key_id not in self.portable_fields for key_id in project_part.AN_ID.findall(key)):
                self.left_out["view_filters"] += 1
            elif value is not None and any(
                key_id not in self.portable_fields for key_id in project_part.AN_ID.findall(str(value))
            ):
                self.left_out["view_filters"] += 1
                if isinstance(value, list):
                    kept[key] = None
            else:
                kept[key] = value
        return kept

    def _item(self, item, labels, assignees):
        row = {"n": self.numbers[item.id], "title": _text(item.name)[: payloads.TITLE_LENGTH]}
        if item.parent_id in self.numbers:
            row["parent"] = self.numbers[item.parent_id]
        if item.description_html:
            row["description_html"] = _text(self._description(item.description_html))
        if item.state_id:
            row["state"] = {"name": item.state.name, "group": status_sets.group(item.state)}
        if item.priority in kinds.PRIORITIES:
            row["priority"] = item.priority
        if labels:
            row["labels"] = labels
        if item.type_id in self.types:
            row["type"] = self.types[item.type_id]
        if item.estimate_point_id:
            row["estimate"] = {"value": item.estimate_point.value}
        for part, day in (("start", item.start_date), ("due", item.target_date)):
            if rule := self._rule(day):
                row[part] = rule
        if assignees and self.people_as_variables:
            row["assignees"] = [{"var": self._person(person)} for person in assignees]
        elif assignees:
            self.left_out["assignees"] += len(assignees)
        if item.id in self.cycle_of:
            row["cycle"] = self.cycle_of[item.id]
        if item.id in self.modules_of:
            row["modules"] = self.modules_of[item.id]
        return row

    def _person(self, person_id):
        return self.people.setdefault(person_id, f"person_{len(self.people) + 1}")

    def _description(self, html):
        def taken(match):
            self.left_out[IN_DESCRIPTIONS[match[1].lower()]] += 1
            return ""

        # Behind the last ">" no tag ends, and to look for that from each "<" takes long.
        end = html.rfind(">") + 1
        return IN_DESCRIPTION.sub(taken, html[:end]) + html[end:]

    def _fields(self):
        """The fields whose values are kept, and why the values of the others that the person sees are not."""
        visible = field_access.visible_fields(self.user_id, {PROJECT: self.project.id})
        self.visible = visible
        roles = FieldRole.objects.filter(field__in=list(visible)).values_list("field", flat=True)
        restricted = {str(id) for id in roles}
        kept, refused = set(), {}
        self.relation_fields = {id for id, one in visible.items() if one.type == "relation"}
        for id, one in visible.items():
            if one.type == WORKED_OUT:
                continue
            if one.type in NOT_KEPT_TYPES:
                refused[id] = "people_files_relations"
            elif id in restricted:
                refused[id] = "restricted_values"
            else:
                kept.add(id)
        self.portable_fields = set(kept)
        return kept, refused

    def _links(self, ids):
        """The relations between saved items, and a count of the others whose other end the person may open."""
        found, others = [], []
        both = Q(issue_id__in=ids) | Q(related_issue_id__in=ids)
        for relation in IssueRelation.objects.filter(both).order_by("created_at"):
            ends = (relation.issue_id, relation.related_issue_id)
            if not all(end in self.numbers for end in ends):
                others.append(next(end for end in ends if end not in self.numbers))
            elif relation.relation_type not in LINKS:
                self.left_out["relations"] += 1
            else:
                type_, reversed_ = LINKS[relation.relation_type]
                one, other = (self.numbers[end] for end in ends)
                found.append({"from": other, "to": one} if reversed_ else {"from": one, "to": other})
                found[-1]["type"] = type_
        if others:
            seen = access.visible_issue_ids(self.user_id, list(set(others)))
            self.left_out["relations"] += sum(1 for other in others if other in seen)
        return found


def _text(value):
    return BRACES.sub("{ {", value or "")


def _day(value):
    return value.date() if hasattr(value, "date") else value


def _labels_of(ids):
    found = {}
    rows = list(IssueLabel.objects.filter(issue_id__in=ids, label__deleted_at=None).select_related("label"))
    arabic = second_names.read("label", [row.label_id for row in rows])
    for row in sorted(rows, key=lambda row: row.created_at):
        label = {"name": row.label.name[: payloads.TEXT_LENGTH]}
        if arabic.get(row.label_id):
            label["name_ar"] = arabic[row.label_id][: payloads.TEXT_LENGTH]
        if row.label.color and re.fullmatch(payloads.COLOR, row.label.color):
            label["color"] = row.label.color
        found.setdefault(row.issue_id, []).append(label)
    return found


def _assignees_of(ids):
    found = {}
    for row in IssueAssignee.objects.filter(issue_id__in=ids).order_by("created_at"):
        found.setdefault(row.issue_id, []).append(str(row.assignee_id))
    return found


def _types_of(issue_type_ids):
    """A type built in goes by its key, which every project has; another by its name, which the place where the
    template is used may have too. A request's type is no work item's."""
    found = {}
    for one in ItemType.objects.filter(issue_type__in=issue_type_ids).exclude(category=ItemType.Category.REQUEST):
        found[one.issue_type_id] = {"key": one.key} if one.key else {"name": one.name_en or one.name_ar}
    return found


class Source(serializers.Serializer):
    kind = serializers.ChoiceField(Template.Kind.choices)
    id = serializers.UUIDField()


class SaveAs(serializers.Serializer):
    source = Source()
    name = views.Names(required=False)
    people_as_variables = serializers.BooleanField(default=False)
    for_schedule = serializers.BooleanField(default=False)


class SaveAsView(PzAPIView):
    """`POST templates/from/`: a private template, published as version 1, of what the person can see of a work item
    and its sub-items, of a cycle and its work items, or of a project. With `?preview=1` what it would hold, and
    nothing is saved."""

    access_rule = "signed_in"

    def post(self, request):
        user, locale = request.user, i18n.current_locale()
        asked = views._checked(SaveAs, request.data)
        kind = asked["source"]["kind"]
        if kind == Template.Kind.PROJECT and asked["for_schedule"]:
            # A schedule makes work in a project; it does not make projects.
            raise views._invalid({"for_schedule": "not_for_projects"})
        content, left_out, project, title = from_source(
            user.id, kind, asked["source"]["id"], people_as_variables=asked["people_as_variables"]
        )
        _check(content, kind, locale)
        saved_without = as_list(left_out, locale)
        never = i18n.t("templates.saved_without.never", locale)
        if request.query_params.get("preview") in ("1", "true"):
            return Response({"counts": payloads.counts(content), "left_out": saved_without, "never_saved": never})
        if "name" in asked:
            names = views._named(asked["name"])
        else:
            names = (title, "") if locale == "en" else ("", title)
        template = _create(user, kind, content, project, names, for_schedule=asked["for_schedule"])
        answer = views._answer(request, template.id, status=201)
        answer.data["left_out"], answer.data["never_saved"] = saved_without, never
        return answer


def for_schedule(user, work_item_id, locale):
    """For "Repeat" on a work item: a template of it and its sub-items as the person sees them, made for one schedule
    and listed under "Repeating" only. Returns the template and the work item's project."""
    content, _left_out, project, title = from_source(user.id, Template.Kind.WORK_ITEM, work_item_id)
    _check(content, Template.Kind.WORK_ITEM, locale)
    names = (title, "") if locale == "en" else ("", title)
    return _create(user, Template.Kind.WORK_ITEM, content, project, names, for_schedule=True), project


def _check(content, kind, locale):
    if problems := payloads.validate(content, kind):
        raise Invalid(
            "template_has_problems",
            {"problems": [problem.as_json(locale) for problem in problems]},
            message_key="templates.template_has_problems",
        )


def _create(user, kind, content, project, names, *, for_schedule):
    """A private template of what was read, published as version 1."""
    name_en, name_ar = names
    with transaction.atomic():
        template = Template.objects.create(
            kind=kind,
            name_en=name_en[:255],
            name_ar=name_ar[:255],
            owner=user,
            source_kind=kind,
            source_project_id=project.id,
            for_schedule=for_schedule,
        )
        template.current_version = TemplateVersion.objects.create(
            template=template,
            number=1,
            format=payloads.FORMAT,
            payload=content,
            counts=payloads.counts(content),
            published_by=user,
        )
        template.save(update_fields=["current_version", "updated_at"])
        audit.record(
            "template.saved_from",
            actor=user,
            target_id=template.id,
            project_id=project.id,
            after={"source_kind": kind, "items": len(content["items"])},
        )
    return template
