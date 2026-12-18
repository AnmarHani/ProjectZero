# SPDX-License-Identifier: AGPL-3.0-only

"""Saving a work item or a cycle as a template (FR-24.41 to FR-24.46; design 11.14, "Saving something as a
template").

What is read is read through the eyes of the person saving: the items they may open and the fields they may see. Then
the table of the design is applied, whatever the options say. People are never kept by name: an assignee is left out,
or becomes a person variable with the option `people_as_variables`. Values of fields with a role restriction, and of
person, file and relation fields, are left out with no option. A relation stays when both its ends are saved. Dates
become distances from the earliest start date among what is saved. Comments, files, links, history and item numbers
are never read. The answer counts what was read and left out.
"""

import re
from collections import Counter

from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import audit, i18n
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.core.views import OdAPIView
from orgdesk.items import field_access, second_names, values
from orgdesk.items.field_models import FieldRole, ItemType
from orgdesk.items.formula import kinds
from orgdesk.org import access
from orgdesk.proj.template_models import Template, TemplateVersion
from orgdesk.proj.tpl import payload as payloads
from orgdesk.proj.tpl import views
from plane.db.models import Cycle, CycleIssue, Issue, IssueAssignee, IssueLabel, IssueRelation

audit.register_action("template.saved_from", "template", keys=("source_kind", "items"))

# What a saved template never holds a value of (FR-24.42). A formula's value is worked out again where it is used.
NOT_KEPT_TYPES = ("person", "file", "relation")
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
# The order of the list of what was left out.
LEFT_OUT = (
    "assignees",
    "mentions",
    "pictures",
    "embedded_items",
    "files",
    "relations",
    "restricted_values",
    "people_files_relations",
    "deeper_items",
)


def from_source(user_id, kind, id, *, people_as_variables=False):
    """`(content, left_out, project, title)` for a work item and its sub-items, or a cycle and its work items.

    A source the person cannot open does not exist for them (404); one they may open but not add work items next to is
    refused (403, FR-24.41). A project is saved once Project templates can be used.
    """
    if kind == Template.Kind.PROJECT:
        raise Conflict("not_available_yet", message_key="templates.project_save_later")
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
        # Without the project's name: emergency access opens one item and nothing else of its project (FR-04.11).
        raise Refused("cannot_save_as_template", message_key="templates.cannot_save_as_template")
    items = _with_sub_items(user_id, top, left_out) if cycle is None else _in_cycle(user_id, cycle)
    if len(items) > payloads.MOST_ITEMS:
        raise Invalid("too_many_items", {"limit": payloads.MOST_ITEMS}, message_key="templates.too_many_to_save")
    content = _Writer(user_id, project, items, cycle, people_as_variables, left_out).write(kind)
    return content, left_out, project, title


def as_list(left_out, locale):
    """What was left out, with counts, in the order of the dialog (FR-24.45)."""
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
    return Issue.issue_objects.select_related("state", "estimate_point")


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
    def __init__(self, user_id, project, items, cycle, people_as_variables, left_out):
        self.user_id, self.project, self.items, self.cycle = user_id, project, items, cycle
        self.people_as_variables, self.left_out = people_as_variables, left_out
        self.numbers = {item.id: n for n, item in enumerate(items, start=1)}
        self.people = {}
        starts = [item.start_date for item in items if item.start_date]
        days = [day for item in items for day in (item.start_date, item.target_date) if day]
        for day, among in ((cycle and cycle.start_date, starts), (cycle and cycle.end_date, days)):
            if day:
                among.append(day.date())
        # The earliest start date; with none, the earliest date of all, so that the distances between dates stay.
        self.anchor = min(starts or days, default=None)

    def write(self, kind):
        content = views.empty_payload(kind)
        ids = list(self.numbers)
        labels, assignees = _labels_of(ids), _assignees_of(ids)
        self.types = _types_of({item.type_id for item in self.items if item.type_id})
        kept_fields, refused = self._fields()
        stored = values.read(ids, [*kept_fields, *refused]) if ids and (kept_fields or refused) else {}
        if self.cycle:
            content["cycles"] = [self._cycle()]
        # A value of a relation field is counted only when the person may open the item it names: otherwise the count
        # would tell of an item that they may not open.
        named = []
        for item in self.items:
            row = self._item(item, labels.get(item.id, []), assignees.get(item.id, []))
            for field_id, value in stored.get(item.id, {}).items():
                if field_id in kept_fields:
                    row.setdefault("fields", {})[field_id] = value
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
        if hasattr(day, "date"):
            day = day.date()
        distance = (day - self.anchor).days
        if distance == 0:
            return "START"
        return f"START + {distance}" if distance > 0 else f"START - {-distance}"

    def _cycle(self):
        cycle = self.cycle
        row = {"n": 1, "name": _text(cycle.name)[: payloads.TEXT_LENGTH]}
        if cycle.description:
            row["description"] = _text(cycle.description)[: payloads.LONG_TEXT_LENGTH]
        for part, day in (("start", cycle.start_date), ("end", cycle.end_date)):
            if rule := self._rule(day):
                row[part] = rule
        return row

    def _item(self, item, labels, assignees):
        row = {"n": self.numbers[item.id], "title": _text(item.name)[: payloads.TITLE_LENGTH]}
        if item.parent_id in self.numbers:
            row["parent"] = self.numbers[item.parent_id]
        if item.description_html:
            row["description_html"] = _text(self._description(item.description_html))
        if item.state_id:
            row["state"] = {"name": item.state.name, "group": item.state.group}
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
        if self.cycle:
            row["cycle"] = 1
        return row

    def _person(self, person_id):
        return self.people.setdefault(person_id, f"person_{len(self.people) + 1}")

    def _description(self, html):
        def taken(match):
            self.left_out[IN_DESCRIPTIONS[match[1].lower()]] += 1
            return ""

        return IN_DESCRIPTION.sub(taken, html)

    def _fields(self):
        """The fields whose values are kept, and why the values of the others that the person sees are not."""
        visible = field_access.visible_fields(self.user_id, {PROJECT: self.project.id})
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


class SaveAsView(OdAPIView):
    """`POST templates/from/`: a private template, published as version 1, of what the person can see of a work item
    and its sub-items, or of a cycle and its work items. With `?preview=1` what it would hold, and nothing is saved."""

    access_rule = "signed_in"

    def post(self, request):
        user, locale = request.user, i18n.current_locale()
        asked = views._checked(SaveAs, request.data)
        kind = asked["source"]["kind"]
        content, left_out, project, title = from_source(
            user.id, kind, asked["source"]["id"], people_as_variables=asked["people_as_variables"]
        )
        if problems := payloads.validate(content, kind):
            raise Invalid(
                "template_has_problems",
                {"problems": [problem.as_json(locale) for problem in problems]},
                message_key="templates.template_has_problems",
            )
        saved_without = as_list(left_out, locale)
        never = i18n.t("templates.saved_without.never", locale)
        if request.query_params.get("preview") in ("1", "true"):
            return Response({"counts": payloads.counts(content), "left_out": saved_without, "never_saved": never})
        if "name" in asked:
            name_en, name_ar = views._named(asked["name"])
        else:
            name_en, name_ar = (title, "") if locale == "en" else ("", title)
        with transaction.atomic():
            template = Template.objects.create(
                kind=kind,
                name_en=name_en[:255],
                name_ar=name_ar[:255],
                owner=user,
                source_kind=kind,
                source_project_id=project.id,
                for_schedule=asked["for_schedule"],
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
        answer = views._answer(request, template.id, status=201)
        answer.data["left_out"], answer.data["never_saved"] = saved_without, never
        return answer
