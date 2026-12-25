# SPDX-License-Identifier: AGPL-3.0-only

"""What a project offers to a file: the fields that a column can fill, and the statuses, labels, people and other
things that a cell can name. Read once for all the rows, as the person who imports may use them."""

from collections import Counter
from typing import NamedTuple

from django.db.models import Q
from django.utils import timezone

from projectzero.core import i18n
from projectzero.items import definitions, field_access, labels, second_names, status_sets
from projectzero.items.formula import kinds
from projectzero.items.imports import names
from projectzero.items.status_models import ProjectStatusSet
from projectzero.proj.tpl import planner
from plane.db.models import Cycle, Label, Module, ProjectMember

CUSTOM = "customproperty_"
DAYS = ("start_date", "due_date")
# Fields whose cells name things that are there already. Those in SEVERAL take more than one.
CHOICES = ("state", "priority", "assignee", "labels", "estimate", "modules", "cycle", "type")
SEVERAL = ("assignee", "labels", "modules")
# What a column cannot give: a file, and what is calculated.
NOT_FROM_A_CELL = ("file", "formula")


class Choice(NamedTuple):
    id: str
    label: str
    # Everything that a cell may call it.
    names: tuple


class Offered(NamedTuple):
    """One field that a column can fill."""

    key: str
    label: str
    names: frozenset
    # Of a custom field.
    field: object = None

    @property
    def type(self):
        return self.field.type if self.field else ""

    @property
    def is_day(self):
        return self.key in DAYS or self.type in ("date", "datetime")

    @property
    def has_choices(self):
        return self.key in CHOICES or self.type in ("dropdown", "labels", "person")

    @property
    def is_people(self):
        return self.key == "assignee" or self.type == "person"

    @property
    def takes_several(self):
        return self.key in SEVERAL or self.type == "labels"


class Offer:
    def __init__(self, person, project, locale):
        self.person, self.project, self.locale = person, project, locale
        self.target = planner.Target(person, project, locale=locale)
        members = ProjectMember.objects.filter(project=project, is_active=True, member__is_active=True)
        members = members.filter(member__is_bot=False)
        self._members = [row.member for row in members.select_related("member").order_by("member__display_name")]
        self.fields = {one.key: one for one in self._fields()}
        # {field key: {choice ID: Choice}} and {field key: {name as compared: choice ID}}
        self.choices, self._by_name = {}, {}
        for key, one in self.fields.items():
            if one.has_choices:
                found = list(self._choices(one))
                self.choices[key] = {choice.id: choice for choice in found}
                self._by_name[key] = _index(found)

    def find(self, key, name):
        """The ID of the choice with this name, or None. A name that two of them have finds neither."""
        return self._by_name[key].get(names.plain(name))

    def may_make(self, key):
        """Whether the person may add a choice to this field: a status, a label or an option."""
        one = self.fields[key]
        if one.field:
            return one.type in ("dropdown", "labels") and field_access.may_manage(self.person.id, one.field.place)
        if key == "state":
            held = ProjectStatusSet.objects.filter(project=self.project).select_related("set").first()
            return self.target.manages and (held is None or status_sets.can_change(self.person.id, held.set))
        return key == "labels" and self.target.manages

    def questions(self):
        """The custom fields as `values.set` asks for them, by ID."""
        return {
            str(one.field.id): {
                "field_id": str(one.field.id),
                "type": one.type,
                "required": one.field.required,
                "options": [{"id": option.id} for option in one.field.options.all() if not option.archived],
                "config": one.field.config,
            }
            for one in self.fields.values()
            if one.field
        }

    def _fields(self):
        project, target = self.project, self.target
        shown = ["title", "description", "state", "priority", "assignee", "start_date", "due_date", "labels"]
        shown += ["parent", "id"]
        shown += ["estimate"] if target.points else []
        shown += ["effort"]
        shown += ["modules"] if project.module_view else []
        shown += ["cycle"] if project.cycle_view else []
        shown += ["type"] if target.types else []
        for key in shown:
            yield Offered(key, i18n.t(names.OWN[key], self.locale), frozenset(names.of_field(key)))
        for id in target.fields:
            field = target.fields[id]
            if id not in target.editable or field.type in NOT_FROM_A_CELL:
                continue
            called = [name for name in (field.name_en, field.name_ar) if name]
            if field.type == "money" and (currency := field.config.get("currency")):
                # As our own export heads the column.
                called += [f"{name} ({currency})" for name in called]
            label = i18n.label(field.name_en, field.name_ar, self.locale)
            yield Offered(f"{CUSTOM}{id}", label, frozenset(map(names.plain, called)), field)

    def _choices(self, one):
        if one.field:
            if one.type == "person":
                return self._people(self._members)
            return (
                _choice(option.id, option.name_en, option.name_ar, self.locale)
                for option in one.field.options.all()
                if not option.archived
            )
        return getattr(self, f"_{one.key}")()

    def _people(self, members):
        """By email address only: two people can have one name."""
        return [Choice(str(user.id), user.display_name or user.email, (user.email,)) for user in members if user.email]

    def _state(self):
        for state, arabic in self.target.states:
            also = i18n.state_name(state.name, arabic, "ar")
            yield Choice(str(state.id), i18n.state_name(state.name, arabic, self.locale), (state.name, arabic, also))

    def _priority(self):
        for key in kinds.PRIORITIES:
            called = [i18n.t(f"exports.priority_{key}", locale) for locale in i18n.LOCALES]
            yield Choice(key, i18n.t(f"exports.priority_{key}", self.locale), (key, *called))

    def _assignee(self):
        return self._people([user for user in self._members if str(user.id) in self.target.members])

    def _labels(self):
        found = self.target.labels.values()
        arabic = second_names.read("label", [label.id for label in found])
        return (_choice(label.id, label.name, arabic.get(label.id, ""), self.locale) for label in found)

    def _estimate(self):
        return (_choice(point.id, point.value, "", self.locale) for point in self.target.points.values())

    def _modules(self):
        rows = Module.objects.filter(project=self.project, archived_at=None).order_by("name")
        return (_choice(id, name, "", self.locale) for id, name in rows.values_list("id", "name"))

    def _cycle(self):
        # Nothing is added to a cycle that has ended.
        rows = Cycle.objects.filter(project=self.project, archived_at=None)
        rows = rows.filter(Q(end_date=None) | Q(end_date__gte=timezone.now())).order_by("name")
        return (_choice(id, name, "", self.locale) for id, name in rows.values_list("id", "name"))

    def _type(self):
        types = {one.id: one for one in self.target.types.values()}
        return (_choice(one.issue_type_id, one.name_en, one.name_ar, self.locale) for one in types.values())


def _choice(id, en, ar, locale):
    return Choice(str(id), i18n.label(en, ar, locale), (en, ar))


def _index(choices):
    pairs = {(names.plain(name), choice.id) for choice in choices for name in choice.names if name}
    count = Counter(name for name, _ in pairs)
    return {name: id for name, id in pairs if count[name] == 1}


# Making what a file names and the project does not have yet

# The colours that the web offers for a label.
COLOURS = ("#FF6900", "#FCB900", "#7BDCB5", "#00D084", "#8ED1FC", "#0693E3", "#ABB8C3", "#EB144C", "#F78DA7", "#9900EF")
_FINISHED = ("done, complete, completed, closed, finished, resolved, مكتمل, منجز, منتهي, مغلق, تم", "completed")
_STOPPED = ("cancelled, canceled, dropped, rejected, ملغى, ملغي, مرفوض", "cancelled")
_BEGUN = (
    "in progress, doing, started, active, ongoing, in review, review, testing, قيد التنفيذ, جار, جاري, قيد المراجعة",
    "started",
)
GROUPS = {names.plain(name): group for called, group in (_FINISHED, _STOPPED, _BEGUN) for name in called.split(",")}
GROUP_COLOURS = {"unstarted": "#60646C", "started": "#F59E0B", "completed": "#46A758", "cancelled": "#9AA4BC"}


def group_of(name):
    """What a new status with this name means for the work: to do, unless the name says otherwise."""
    return GROUPS.get(names.plain(name), "unstarted")


def make(offer, wanted):
    """Add the choices `{field key: [names]}` in the caller's transaction. The caller asked `may_make`."""
    for key, called in wanted.items():
        one = offer.fields[key]
        if one.field:
            definitions.update(offer.person, one.field, {"options": [*_kept(one.field), *map(_option, called)]})
        elif key == "state":
            held = status_sets.current(offer.person.id, offer.project.id, writing=True)
            collection = status_sets.lock(held.id, offer.person.id)
            for name in called:
                group = group_of(name)
                new = {"name": _both(name), "group": group, "color": GROUP_COLOURS[group]}
                status_sets.change(offer.person, collection, new)
        else:
            _labels(offer, called)


def _both(name):
    """In the language that it is written in."""
    is_arabic = any("\u0600" <= char <= "\u06ff" for char in name)
    return {"en": "", "ar": name} if is_arabic else {"en": name, "ar": ""}


def _kept(field):
    return [
        {"id": option.id, "label": {"en": option.name_en, "ar": option.name_ar}, "color": option.color}
        for option in field.options.all()
        if not option.archived
    ]


def _option(name):
    return {"label": _both(name), "color": ""}


def _labels(offer, called):
    for index, name in enumerate(called, len(offer.target.labels)):
        Label.objects.create(project=offer.project, name=name, color=COLOURS[index % len(COLOURS)])
    labels.refresh()
