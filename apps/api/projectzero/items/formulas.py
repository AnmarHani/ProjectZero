# SPDX-License-Identifier: AGPL-3.0-only

"""Formula fields: checking and saving a formula, and keeping its result on every item up to date (8.2).

The language itself is `items.formula`, which reads nothing. This module gives it the fields a person may use, the
values of one item and of its sub-items, and stores the results as ordinary values, so that filters, sorting,
grouping, exports and dashboards treat a formula like any other field.

When it runs:
- a custom value of an item changes: in the same transaction (`values.on_set`);
- logged minutes or the time estimate change: the item and any parent totals in the same transaction (`time_changed`);
- a formula is saved: every item it applies to, in batches (`items.formula_changed`);
- a sub-item changes and its parent adds it up: the parent, as a job (`items.recalculate`);
- midnight where the organization is: items with a formula that uses `TODAY` (`items.formulas_today`);
- a built-in of an item changes (dates, estimate, priority, status): the change trigger (11.5) enqueues
  `items.recalculate` for it.
"""

import hashlib
from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.db import connection, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.functional import SimpleLazyObject

from projectzero.core import calendar, i18n, jobs
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORGANIZATION, PROJECT
from projectzero.items import changes, field_access, fields, status_sets, values
from projectzero.items.effort_models import Effort
from projectzero.items.field_models import Field, Formula, FormulaDep
from projectzero.items.formula import (
    Choice,
    Env,
    FieldInput,
    FieldTable,
    Input,
    Problem,
    Result,
    WeekCalendar,
    check,
    evaluate,
    kinds,
    recheck,
)
from projectzero.items.formula.deps import in_order, loop_through
from projectzero.items.formula.text import to_text
from projectzero.org import access
from projectzero.org.access import places
from projectzero.proj.time_models import TimeEntry
from plane.db.models import Issue

BATCH = 1_000
MAX_PARENT_DEPTH = 20
# The columns of a work item that formulas read as built-ins.
_BUILTIN_COLUMNS = {
    "start_date": "start_date",
    "due_date": "target_date",
    "priority": "priority",
    "estimate": "estimate_point__value",
}
_COLUMN_BUILTINS = {
    "start_date": "start_date",
    "target_date": "due_date",
    "priority": "priority",
    "state_id": "status_group",
    "estimate_point_id": "estimate",
}
_PARENT_COLUMNS = frozenset(("parent_id", "deleted_at", "archived_at"))


# Checking and saving


def table(rows, currency=None):
    """The fields a formula may name, from `Field` rows that the person may see."""
    currency = currency or OrgSettings.get().currency
    return FieldTable(
        FieldInput(
            str(field.id),
            field.name_en or field.name_ar,
            kinds.of_field(field.type, field.config, currency),
            names=(field.name_en, field.name_ar),
        )
        for field in rows
    )


def check_at(user_id, place, source, own_id=None):
    """`source` checked against the fields of `place` that the person may see. A field they may not see is unknown to
    their formula, so a formula can neither read nor reveal it."""
    visible = field_access.visible_fields(user_id, place)
    return check(source, table(visible.values()), own_id=own_id)


def result_type_of(field):
    """The stored value type (column kind) a formula field uses, or None when it has none yet."""
    return fields.stored_type(field.type, field.config)


def _lock_scope(place):
    """Serialize formula saves in the same scope so two concurrent saves cannot close a loop."""
    [(kind, value)] = place.items()
    digest = hashlib.blake2b(f"pz_formula_scope:{kind}:{value}".encode(), digest_size=8).digest()
    key = int.from_bytes(digest, "big", signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [key])


def prepare(user_id, field, source):
    """`(config, checked, problems)` for a formula field that is about to be saved. `problems` is empty when it can be
    saved. Refuses a formula that would read itself through other formulas."""
    _lock_scope(field.place)
    visible = field_access.visible_fields(user_id, field.place)
    checked = check(source, table(visible.values()), own_id=field.id)
    if not checked.ok:
        return None, checked, checked.problems
    reads = {item.id for item in checked.inputs if item.kind == "field" and not item.via_children}
    graph = _graph(field.place) | {str(field.id): reads}
    loop = loop_through(graph, str(field.id))
    if loop:
        locale = i18n.current_locale()
        shown = [id for id in loop if id in visible]
        rows = Field.objects.filter(id__in=shown).values_list("id", "name_en", "name_ar")
        names = {str(id): i18n.label(en, ar, locale) for id, en, ar in rows}
        names[str(field.id)] = i18n.label(field.name_en, field.name_ar, locale)
        named = ", ".join(names[id] for id in loop if id in names and names[id])
        return None, checked, [Problem("makes_a_loop", 0, len(source), {"names": named})]
    config = {"source": source, "result_type": str(checked.type)}
    if checked.type.kind == kinds.MONEY:
        config["currency"] = checked.type.currency
    return config, checked, []


def save(field, checked):
    """Store the formula of a field that was just saved, and calculate it again everywhere."""
    Formula.objects.update_or_create(
        field=field,
        defaults={
            "source": field.config["source"],
            "tree": checked.tree,
            "result_type": str(checked.type),
            "uses_today": checked.uses_today,
            "uses_children": checked.uses_children,
        },
    )
    FormulaDep.objects.filter(formula_field=field).delete()
    FormulaDep.objects.bulk_create(
        FormulaDep(
            formula_field=field,
            dep_field_id=read.id if read.kind == "field" else None,
            dep_builtin=read.id if read.kind == "builtin" else "",
            via_children=read.via_children,
        )
        for read in checked.inputs
    )
    jobs.enqueue("items.formula_changed", {"field_id": str(field.id)}, dedupe_key=f"formula_changed:{field.id}")
    if checked.uses_today:
        _today_later()


def after_change(field):
    """A field was deleted, restored or changed its type: the formulas that read it are calculated again everywhere,
    and so is the field itself when it is one."""
    ids = set(FormulaDep.objects.filter(dep_field=field).values_list("formula_field_id", flat=True))
    if field.type in fields.COMPUTED:
        ids.add(field.id)
    for id in ids:
        jobs.enqueue("items.formula_changed", {"field_id": str(id)}, dedupe_key=f"formula_changed:{id}")


def forget(field):
    """A formula field that became another type."""
    Formula.objects.filter(field=field).delete()
    FormulaDep.objects.filter(formula_field=field).delete()


def source_of(field, locale=None):
    """Use stable references for editing, or current names for display in a given locale."""
    try:
        tree = field.formula.tree
    except Formula.DoesNotExist:
        return field.config.get("source", "") if locale else None
    if locale is None:
        return to_text(tree, lambda kind, id: None)
    rows = Field.objects.filter(id__in=_field_ids(tree)).values_list("id", "name_en", "name_ar")
    names = {str(id): i18n.label(en, ar, locale) for id, en, ar in rows}

    def name_of(kind, id):
        return i18n.t(f"formulas.input.{id}", locale) if kind == "builtin" else names.get(id)

    return to_text(tree, name_of)


def _graph(place):
    """`{formula field ID: {field IDs it reads on the item itself}}` for the formulas that apply at `place`."""
    graph = {}
    formulas = [str(field.id) for field in field_access.fields_at(place) if field.type in fields.COMPUTED]
    rows = FormulaDep.objects.filter(formula_field__in=formulas, dep_field__isnull=False, via_children=False)
    for formula, read in rows.values_list("formula_field_id", "dep_field_id"):
        graph.setdefault(str(formula), set()).add(str(read))
    return graph


def _field_ids(node):
    if node["k"] == "field":
        return [node["id"]]
    below = [node["arg"]] if node["k"] == "neg" else node.get("args", [])
    return [id for child in below for id in _field_ids(child)]


# Calculating


def working_calendar():
    """One calendar per batch of field or template formulas, loaded only if a rule needs it."""

    def load():
        week = calendar.working_week()
        return WeekCalendar(week.workdays, week.holidays, week.week_starts)

    return SimpleLazyObject(load)


class Context:
    """What the formulas of a project need, read once for a whole batch of items."""

    def __init__(self):
        self.settings = OrgSettings.get()
        self.tz = _zone(self.settings)
        self.calendar = working_calendar()
        self._projects = {}

    def today(self):
        return timezone.now().astimezone(self.tz).date()

    def project(self, project_id):
        """`(fields that apply, their table, their stored types)`."""
        if project_id not in self._projects:
            applying = {str(field.id): field for field in field_access.fields_at({PROJECT: project_id})}
            stored = {id: fields.stored_type(field.type, field.config) for id, field in applying.items()}
            self._projects[project_id] = (applying, table(applying.values(), self.settings.currency), stored)
        return self._projects[project_id]


@transaction.atomic
def recalculate(issue_id, context=None, level=0):
    """Calculate every formula of one item again, in order, and store the results that changed. Returns the IDs of the
    formula fields whose result changed."""
    # Take the same lock as time_changed before reading inputs, so a job cannot overwrite a newer edit.
    item = _item(issue_id, lock=True)
    if item is None:
        return []
    changed = _calculate(item, context or Context())
    if item["parent_id"] and level < MAX_PARENT_DEPTH and _parent_reads(changed):
        later([item["parent_id"]], level=level + 1)
    return changed


def _parent_reads(changed):
    return (
        bool(changed)
        and FormulaDep.objects.filter(dep_field__in=changed, via_children=True, formula_field__hidden_at=None).exists()
    )


def time_changed(issue_id, which="logged_time"):
    """Update results inside the time write, including parent totals of time itself or of a dependent field. `which` is
    the built-in that changed, `logged_time` or `estimated_time`."""
    project = Issue.objects.filter(id=issue_id).values("project_id")
    reads = set(
        FormulaDep.objects.filter(
            Q(formula_field__project_id__in=project) | Q(formula_field__scope_type=ORGANIZATION),
            dep_builtin=which,
            formula_field__hidden_at=None,
        ).values_list("via_children", flat=True)
    )
    if not reads:
        return

    context = Context()
    reads_item = False in reads
    reads_children = True in reads
    for level in range(MAX_PARENT_DEPTH + 1):
        # As in values.set, serialize concurrent writes before reading the totals.
        item = _item(issue_id, lock=True)
        if not item:
            return
        changed = _calculate(item, context) if reads_item or level > 0 else []
        if not item["parent_id"]:
            return
        if not (level == 0 and reads_children) and not _parent_reads(changed):
            return
        issue_id = item["parent_id"]


def _calculate(item, context):
    applying, fields_table, stored_types = context.project(item["project_id"])
    formulas = {id: field for id, field in applying.items() if field.type in fields.COMPUTED and _formula(field)}
    if not formulas:
        return []
    own = values.read_stored([item["id"]], stored_types)[item["id"]]
    graph = {id: {read for read in _reads(field) if read in formulas} for id, field in formulas.items()}
    results = {}
    for id in in_order(graph):
        formula = formulas[id].formula
        checked = recheck(formula.tree, fields_table, own_id=id)
        if not checked.ok or str(checked.type) != formula.result_type:
            # A field it reads was deleted or got another type since the formula was saved.
            result = Result(None, "stale")
        else:
            result = _evaluate(checked, item, own, formula, applying, stored_types, context)
        results[id] = (stored_types[id], result.value, "" if result.error == "empty" else result.error)
        if result.value is None:
            own.pop(id, None)
        else:
            own[id] = result.value
    return values.write_results(item["id"], results)


def sample(user_id, checked, issue_id):
    """The result of a formula that is being written, on an item that the person may open, or None when they may not.
    Only what they may see goes in, because the formula itself can only name such fields."""
    projects, _ = access.readable(user_id)
    item = _item(issue_id, project__in=projects)
    if item is None:
        return None
    context = Context()
    applying, _, stored_types = context.project(item["project_id"])
    visible = field_access.visible_fields(user_id, {PROJECT: item["project_id"]})
    if any(read.kind == "field" and read.id not in visible for read in checked.inputs):
        return None
    applying = {id: field for id, field in applying.items() if id in visible}
    own = values.read_stored([item["id"]], {id: stored_types[id] for id in applying})[item["id"]]
    return _evaluate(checked, item, own, None, applying, stored_types, context)


def as_json(result, result_type, locale):
    """`{value, error, message}` for the editor."""
    value, kind = result.value, kinds.Type.parse(result_type).kind
    if value is not None:
        stored = {kinds.MONEY: "money", kinds.DATE: "date", kinds.DATETIME: "datetime", kinds.NUMBER: "number"}
        value = values.as_json(stored.get(kind, ""), value, {"currency": kinds.Type.parse(result_type).currency})
    error = result.error
    return {"value": value, "error": error, "message": i18n.t(f"formulas.result.{error}", locale) if error else ""}


def later(issue_ids, level=0):
    """Calculate these items again in a job, normally within a second. The results go with the change that asks."""
    if issue_ids:
        ids, chain = sorted({str(id) for id in issue_ids}), changes.current()
        key = f"recalculate:{ids[0]}:{chain}" if len(ids) == 1 else None
        jobs.enqueue("items.recalculate", {"issue_ids": ids, "level": level, "chain": chain}, dedupe_key=key)


def _item(issue_id, *, lock=False, **where):
    """A work item of a project. A department's queue holds requests, whose fields are questions without formulas."""
    rows = _items().filter(id=issue_id, **where)
    if lock:
        rows = rows.select_for_update(of=("self",), no_key=True)
    return rows.values("id", "project_id", "parent_id", *_BUILTIN_COLUMNS.values()).first()


def _evaluate(checked, item, own, formula, applying, stored_types, context):
    if "logged_time" not in item and Input("builtin", "logged_time") in checked.inputs:
        _load_logged_time([item])
    if "estimated_time" not in item and Input("builtin", "estimated_time") in checked.inputs:
        _load_estimated_time([item])
    if "status_group" not in item and Input("builtin", "status_group") in checked.inputs:
        _load_status_groups([item])
    env = Env(
        today=context.today(),
        tz=context.tz,
        locale=context.settings.default_locale,
        calendar=context.calendar,
        fields={id: _as_input(applying[id], value) for id, value in own.items() if id in applying},
        builtins=_builtins(item),
        children=_children(item, checked, applying, stored_types) if checked.uses_children else {},
    )
    return evaluate(checked.tree, checked.type, env)


def _formula(field):
    try:
        return field.formula
    except Formula.DoesNotExist:
        return None


def _reads(field):
    return set(_field_ids(field.formula.tree))


def _as_input(field, value):
    """A stored value as the formula language takes it: an option as a `Choice` with both its names."""
    if field.type != "dropdown" or value is None:
        return value
    for option in field.options.all():
        if str(option.id) == str(value):
            return Choice(str(option.id), option.name_en or option.name_ar, (option.name_en, option.name_ar))
    return None


def _builtins(item):
    found = {key: item[column] for key, column in _BUILTIN_COLUMNS.items()}
    try:
        found["estimate"] = Decimal(found["estimate"]) if found["estimate"] not in (None, "") else None
    except InvalidOperation:
        # An estimate in T-shirt sizes has no number.
        found["estimate"] = None
    if found["estimate"] is not None and not found["estimate"].is_finite():
        found["estimate"] = None
    if found["priority"] not in kinds.PRIORITIES:
        found["priority"] = None
    found["status_group"] = item.get("status_group")
    if found["status_group"] not in kinds.STATUS_GROUPS:
        found["status_group"] = None
    found["logged_time"] = item.get("logged_time")
    found["estimated_time"] = item.get("estimated_time")
    return found


def _load_status_groups(items):
    """Only join the status tables when a formula actually reads a status."""
    rows = Issue.objects.filter(id__in=[item["id"] for item in items]).annotate(group=status_sets.group_column())
    groups = dict(rows.values_list("id", "group"))
    for item in items:
        item["status_group"] = groups.get(item["id"])


def _load_logged_time(items):
    """Sum whole minutes per item before converting to decimal hours. Round only the final formula result."""
    rows = TimeEntry.finished().filter(issue_id__in=[item["id"] for item in items])
    minutes = dict(rows.order_by().values_list("issue_id").annotate(total=Sum("minutes")))
    for item in items:
        item["logged_time"] = Decimal(minutes.get(item["id"], 0)) / 60


def _load_estimated_time(items):
    """In hours, as logged time is. Nothing where nobody has estimated."""
    minutes = dict(
        Effort.objects.filter(issue_id__in=[item["id"] for item in items]).values_list("issue_id", "minutes")
    )
    for item in items:
        item["estimated_time"] = Decimal(minutes[item["id"]]) / 60 if item["id"] in minutes else None


def _children(item, checked, applying, stored_types):
    """`{(kind, id): [value of each sub-item]}` for what the formula adds up on sub-items."""
    rows = list(
        Issue.objects.filter(
            parent_id=item["id"], project_id=item["project_id"], deleted_at=None, archived_at=None
        ).values("id", *_BUILTIN_COLUMNS.values())
    )
    reads = [read for read in checked.inputs if read.via_children]
    if not rows or not reads:
        return {}
    if Input("builtin", "logged_time", via_children=True) in reads:
        _load_logged_time(rows)
    if Input("builtin", "estimated_time", via_children=True) in reads:
        _load_estimated_time(rows)
    if Input("builtin", "status_group", via_children=True) in reads:
        _load_status_groups(rows)
    wanted = {read.id: stored_types[read.id] for read in reads if read.kind == "field" and read.id in applying}
    child_values = values.read_stored([row["id"] for row in rows], wanted)
    found = {}
    for read in reads:
        if read.kind == "builtin":
            found["builtin", read.id] = [_builtins(row)[read.id] for row in rows]
        elif read.id in wanted:
            field = applying[read.id]
            found["field", read.id] = [_as_input(field, child_values[row["id"]].get(read.id)) for row in rows]
    return found


def _zone(settings):
    try:
        return ZoneInfo(settings.timezone)
    except (ValueError, KeyError):
        return ZoneInfo("UTC")


def _today_later():
    """The next run at midnight where the organization is."""
    tz = _zone(OrgSettings.get())
    tomorrow = timezone.now().astimezone(tz).date() + timedelta(days=1)
    jobs.enqueue(
        "items.formulas_today", {}, run_at=datetime.combine(tomorrow, time(0, 1), tz), dedupe_key="formulas_today"
    )


def _items():
    return Issue.objects.filter(deleted_at=None, project__in=places.projects())


def _items_of(field):
    rows = _items()
    if field.scope_type == Field.Scope.PROJECT:
        return rows.filter(project_id=field.project_id)
    if field.scope_type == ORGANIZATION:
        return rows
    # A department's fields are the questions of its requests, which formulas do not reach.
    return rows.none()


@values.on_set
def _after_values(issue_id, field_ids):
    """A custom value changed: the item's formulas in the same transaction, so that the result is there when the save
    returns, and its parent's in a job when the parent adds the field up."""
    reads = set(
        FormulaDep.objects.filter(dep_field__in=list(field_ids), formula_field__hidden_at=None).values_list(
            "via_children", flat=True
        )
    )
    if False in reads:
        recalculate(issue_id)
    if True in reads:
        later(
            Issue.all_objects.filter(id=issue_id, parent__isnull=False).values_list("parent_id", flat=True),
            level=1,
        )


@changes.listen
def after_item_change(change):
    """A built-in, parent link, or lifecycle column changed on a work item.

    Ignores `field:*` columns because custom values recalculate synchronously in `_after_values`, and formula writes
    themselves emit `field:<formula_id>` which must never loop back here.
    """
    touched_builtins = {_COLUMN_BUILTINS[col] for col in change.columns if col in _COLUMN_BUILTINS}
    parent_touched = change.created or change.deleted or bool(change.columns & _PARENT_COLUMNS)
    if not touched_builtins and not parent_touched:
        return
    if not Issue.all_objects.filter(id=change.issue_id, project__in=places.projects()).exists():
        return
    recalc_self = False
    recalc_parent = False
    if change.created:
        recalc_self = FormulaDep.objects.filter(
            dep_builtin__gt="", via_children=False, formula_field__hidden_at=None
        ).exists()
        recalc_parent = FormulaDep.objects.filter(via_children=True, formula_field__hidden_at=None).exists()
    else:
        if touched_builtins:
            reads = set(
                FormulaDep.objects.filter(dep_builtin__in=touched_builtins, formula_field__hidden_at=None).values_list(
                    "via_children", flat=True
                )
            )
            recalc_self = False in reads
            recalc_parent = True in reads
        if parent_touched and not recalc_parent:
            recalc_parent = FormulaDep.objects.filter(via_children=True, formula_field__hidden_at=None).exists()
    with changes.carry_on(change.chain):
        if recalc_self and not change.deleted:
            recalculate(change.issue_id)
        if recalc_parent:
            later(
                Issue.all_objects.filter(id=change.issue_id, parent__isnull=False).values_list("parent_id", flat=True),
                level=1,
            )


def _merge_recalc(queued, new):
    return queued | {
        "issue_ids": sorted({*queued["issue_ids"], *new["issue_ids"]}),
        "level": min(queued.get("level", 0), new.get("level", 0)),
    }


@jobs.handler("items.recalculate", merge=_merge_recalc)
def _recalculate_job(payload):
    _each(payload["issue_ids"], level=payload.get("level", 0), chain=payload.get("chain", ""))


@jobs.handler("items.formula_changed")
def _formula_changed(payload):
    """Every item the formula applies to, a thousand at a time; the rest in the next job."""
    field = Field.objects.filter(id=payload["field_id"], hidden_at=None, type__in=fields.COMPUTED).first()
    if field is None:
        return
    rows = _items_of(field).order_by("id")
    if payload.get("after"):
        rows = rows.filter(id__gt=payload["after"])
    batch = list(rows.values_list("id", flat=True)[:BATCH])
    _each(batch)
    if len(batch) == BATCH:
        jobs.enqueue(
            "items.formula_changed",
            {"field_id": payload["field_id"], "after": str(batch[-1])},
            dedupe_key=f"formula_changed:{payload['field_id']}:{batch[-1]}",
        )


@jobs.handler("items.formulas_today")
def _formulas_today(payload):
    """At midnight, every open item with a formula that uses `TODAY`. Closed items keep their last result, so that one
    night cannot start thousands of automation runs."""
    using = list(Field.objects.filter(hidden_at=None, formula__uses_today=True))
    if using:
        rows = _items().exclude(state__group__in=status_sets.FINISHED)
        if all(field.scope_type == Field.Scope.PROJECT for field in using):
            rows = rows.filter(project__in={field.project_id for field in using})
        _each(rows.order_by("id").values_list("id", flat=True).iterator())
        _today_later()


def _each(issue_ids, level=0, chain=""):
    """One transaction for each item, so that a batch never holds the rows of a thousand items at once."""
    context = Context()
    for issue_id in issue_ids:
        with changes.carry_on(chain):
            recalculate(issue_id, context, level=level)
