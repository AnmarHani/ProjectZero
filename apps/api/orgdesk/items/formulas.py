# SPDX-License-Identifier: AGPL-3.0-only

"""Formula fields: checking and saving a formula, and keeping its result on every item up to date (FR-19, 8.2).

The language itself is `items.formula`, which reads nothing. This module gives it the fields a person may use, the
values of one item and of its sub-items, and stores the results as ordinary values, so that filters, sorting,
grouping, exports and dashboards treat a formula like any other field (FR-19.4).

When it runs:
- a custom value of an item changes: in the same transaction (`values.on_set`);
- a formula is saved: every item it applies to, in batches (`items.formula_changed`);
- a sub-item changes and its parent adds it up: the parent, as a job (`items.recalculate`);
- midnight where the organization is: items with a formula that uses `TODAY` (`items.formulas_today`);
- a built-in of an item changes (dates, estimate, priority, status): the change trigger (11.5) enqueues
  `items.recalculate` for it.
"""

from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from orgdesk.core import jobs
from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import ORGANIZATION, PROJECT
from orgdesk.items import field_access, fields, values
from orgdesk.items.field_models import Field, Formula, FormulaDep
from orgdesk.items.formula import Choice, Env, FieldInput, FieldTable, Problem, check, evaluate, kinds, recheck
from orgdesk.items.formula.deps import in_order, loop_through
from orgdesk.items.formula.text import to_text
from plane.db.models import Issue

BATCH = 1_000
# The columns of a work item that formulas read as built-ins.
_BUILTIN_COLUMNS = {
    "start_date": "start_date",
    "due_date": "target_date",
    "priority": "priority",
    "status_group": "state__group",
    "estimate": "estimate_point__value",
}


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
    their formula, so a formula can neither read nor reveal it (FR-08.3)."""
    visible = field_access.visible_fields(user_id, place)
    return check(source, table(visible.values()), own_id=own_id)


def prepare(user_id, field, source):
    """`(config, checked, problems)` for a formula field that is about to be saved. `problems` is empty when it can be
    saved. Refuses a formula that would read itself through other formulas (FR-19 edge cases)."""
    checked = check_at(user_id, field.place, source, own_id=field.id)
    if not checked.ok:
        return None, checked, checked.problems
    reads = {item.id for item in checked.inputs if item.kind == "field" and not item.via_children}
    graph = _graph(field.place) | {str(field.id): reads}
    loop = loop_through(graph, str(field.id))
    if loop:
        names = dict(Field.objects.filter(id__in=loop).values_list("id", "name_en"))
        named = ", ".join(names.get(_uuid(id)) or str(field.name_en or field.name_ar) for id in loop)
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


def source_of(field, locale):
    """The formula as its author edits it, with the current names of the fields it reads."""
    formula = getattr(field, "formula", None)
    if formula is None:
        return field.config.get("source", "")
    names = {
        str(id): (en, ar)
        for id, en, ar in Field.objects.filter(id__in=_field_ids(formula.tree)).values_list("id", "name_en", "name_ar")
    }

    def name_of(kind, id):
        if kind == "builtin":
            from orgdesk.core.i18n import catalogue

            return catalogue(locale, "formulas")[f"input.{id}"]
        en, ar = names.get(id, ("", ""))
        return (ar or en) if locale == "ar" else (en or ar)

    return to_text(formula.tree, name_of)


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


def _uuid(id):
    from uuid import UUID

    return UUID(id)


# Calculating


def recalculate(issue_id):
    """Calculate every formula of one item again, in order, and store the results that changed. Returns the IDs of the
    formula fields whose result changed."""
    item = (
        Issue.objects.filter(id=issue_id, deleted_at=None)
        .values("id", "project_id", "parent_id", *_BUILTIN_COLUMNS.values())
        .first()
    )
    if item is None:
        return []
    applying = {str(field.id): field for field in field_access.fields_at({PROJECT: item["project_id"]})}
    formulas = {id: field for id, field in applying.items() if field.type in fields.COMPUTED and _formula(field)}
    if not formulas:
        return []
    settings = OrgSettings.get()
    stored_types = {id: fields.stored_type(field.type, field.config) for id, field in applying.items()}
    own = values.read_stored([item["id"]], stored_types)[item["id"]]
    graph = {id: {read for read in _reads(field) if read in formulas} for id, field in formulas.items()}
    fields_table = table(applying.values(), settings.currency)
    tz = _zone(settings)
    results = {}
    for id in in_order(graph):
        field = formulas[id]
        checked = recheck(field.formula.tree, fields_table, own_id=id)
        if not checked.ok or str(checked.type) != field.formula.result_type:
            results[id] = (stored_types[id], None, "stale")
            continue
        env = Env(
            today=timezone.now().astimezone(tz).date(),
            tz=tz,
            locale=settings.default_locale,
            fields={key: _as_input(applying[key], value) for key, value in own.items() if key in applying},
            builtins=_builtins(item),
            children=_children(item, field.formula, applying, stored_types) if field.formula.uses_children else {},
        )
        result = evaluate(checked.tree, checked.type, env)
        results[id] = (stored_types[id], result.value, result.error)
        if result.value is not None:
            own[id] = result.value
        else:
            own.pop(id, None)
    changed = values.write_results(item["id"], results)
    if changed and item["parent_id"]:
        later([item["parent_id"]])
    return changed


def later(issue_ids):
    """Calculate these items again in a job, normally within a second."""
    if issue_ids:
        ids = sorted({str(id) for id in issue_ids})
        jobs.enqueue(
            "items.recalculate", {"issue_ids": ids}, dedupe_key=f"recalculate:{ids[0]}" if len(ids) == 1 else None
        )


def _formula(field):
    try:
        return field.formula
    except Formula.DoesNotExist:
        return None


def _reads(field):
    return set(_field_ids(field.formula.tree))


def _as_input(field, value):
    """A stored value as the formula language takes it: an option as a `Choice` with both its names."""
    if field.type != "dropdown":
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
    if found["priority"] not in kinds.PRIORITIES:
        found["priority"] = None
    if found["status_group"] not in kinds.STATUS_GROUPS:
        found["status_group"] = None
    return found


def _children(item, formula, applying, stored_types):
    rows = list(Issue.objects.filter(parent_id=item["id"], deleted_at=None).values("id", *_BUILTIN_COLUMNS.values()))
    if not rows:
        return {}
    reads = FormulaDep.objects.filter(formula_field=formula.field_id, via_children=True)
    found = {}
    child_values = values.read_stored([row["id"] for row in rows], stored_types)
    for read in reads:
        if read.dep_field_id:
            key, id = ("field", str(read.dep_field_id))
            field = applying.get(id)
            found[key, id] = [_as_input(field, child_values[row["id"]].get(id)) for row in rows] if field else []
        else:
            found["builtin", read.dep_builtin] = [_builtins(row)[read.dep_builtin] for row in rows]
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


def _items_of(field):
    rows = Issue.objects.filter(deleted_at=None)
    if field.scope_type == Field.Scope.PROJECT:
        return rows.filter(project_id=field.project_id)
    if field.scope_type == ORGANIZATION:
        return rows
    # A department's fields are the questions of its requests, which formulas do not reach.
    return rows.none()


@values.on_set
def _after_values(issue_id, field_ids):
    """A custom value changed: the item's formulas, in the same transaction, so the result is there when the save
    returns (design 8.2)."""
    if field_ids and FormulaDep.objects.filter(dep_field__in=field_ids).exists():
        recalculate(issue_id)


@jobs.handler(
    "items.recalculate", merge=lambda queued, new: {"issue_ids": sorted({*queued["issue_ids"], *new["issue_ids"]})}
)
def _recalculate_job(payload):
    for issue_id in payload["issue_ids"]:
        with transaction.atomic():
            recalculate(issue_id)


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
    for issue_id in batch:
        with transaction.atomic():
            recalculate(issue_id)
    if len(batch) == BATCH:
        jobs.enqueue("items.formula_changed", {"field_id": payload["field_id"], "after": str(batch[-1])})


@jobs.handler("items.formulas_today")
def _formulas_today(payload):
    """At midnight, every open item with a formula that uses `TODAY`. Closed items keep their last result, so that one
    night does not start thousands of automation runs (design 8.2)."""
    using = Field.objects.filter(hidden_at=None, formula__uses_today=True)
    if not using.exists():
        return
    where = Q()
    for field in using:
        where |= Q(project_id=field.project_id) if field.scope_type == Field.Scope.PROJECT else Q()
    rows = Issue.objects.filter(where, deleted_at=None).exclude(state__group__in=("completed", "cancelled"))
    for issue_id in rows.values_list("id", flat=True).iterator():
        with transaction.atomic():
            recalculate(issue_id)
    _today_later()
