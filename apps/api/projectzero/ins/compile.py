# SPDX-License-Identifier: AGPL-3.0-only

"""Compile and execute a dashboard card spec over a `Scoped` queryset.

Every database query runs over a `Scoped` queryset from `org.access.scoped` inside a transaction bounded by
`statement_timeout = 5000` ms. Aggregates are pure Django ORM expressions; no SQL text is built from input.
"""

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from django.db import OperationalError, connection, transaction
from django.db.models import (
    Aggregate,
    Avg,
    Case,
    Count,
    DecimalField,
    F,
    FloatField,
    IntegerField,
    Max,
    Min,
    Q,
    Subquery,
    Sum,
    When,
)
from django.db.models import Value as DbValue

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.models import OrgSettings
from projectzero.ins import buckets, comparison, kinds_more, spec
from projectzero.ins.sources import Source
from projectzero.items import field_access, fields, money, values
from projectzero.org.access.scoped import Scoped
from plane.db.models import User

MAX_GROUPS = 50
MIN_RATINGS = 5
STATEMENT_TIMEOUT_MS = 5000
# Measures of which an empty period is a zero and not unknown.
ADDS_UP = ("count", "sum")

CUSTOM_MEASURE_TYPES = frozenset(("number", "money", "rating", "progress"))
CUSTOM_GROUP_TYPES = frozenset(("dropdown", "labels", "person", "checkbox", "rating"))
CUSTOM_DATE_TYPES = frozenset(("date", "datetime"))

_PLAIN_QUANT = Decimal("0.000001")
_VALUE_NUMBER_FIELD = DecimalField(max_digits=20, decimal_places=6)


class CardProblem(Exception):
    """A card-level problem that answers `200 Result` with `error` set instead of numbers."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class Median(Aggregate):
    """Exact continuous median via PostgreSQL's `percentile_cont(0.5) WITHIN GROUP (ORDER BY ...)`."""

    function = "PERCENTILE_CONT"
    template = "%(function)s(0.5) WITHIN GROUP (ORDER BY %(expressions)s)"
    output_field = FloatField()


_AGG_FN = {
    "sum": Sum,
    "avg": Avg,
    "median": Median,
    "min": Min,
    "max": Max,
}


@dataclass(frozen=True)
class CompiledMeasure:
    fn: str
    label: str
    unit: str | None
    is_money: bool
    expression: Any = None
    number_field: UUID | None = None


@dataclass(frozen=True)
class CompiledGroup:
    key: str
    bucket: str | None
    key_type: str
    annotate: Callable[[Any, str], Any]
    field: Any = None
    stored_type: str | None = None
    match: Callable[[Any, Any], Any] | None = None


@dataclass(frozen=True)
class CompiledCombine:
    op: str
    unit: str | None
    is_money: bool
    target: Decimal | None = None


@dataclass(frozen=True)
class Plan:
    kind: str
    source: Source
    measures: list[CompiledMeasure]
    group: CompiledGroup | None
    combine: CompiledCombine | None
    sort: str
    now: Any
    locale: str
    viewer_id: Any
    currency: str | None


def compile_plan(kind, checked_spec, source, viewer_id, locale, now):
    """Validate field access, types, buckets and currencies, returning a `Plan` or raising `CardProblem`."""
    visible = _load_visible(checked_spec, source, viewer_id)
    currency = checked_spec.get("currency")
    measures = [
        _compile_measure(m, source, visible, locale, now, viewer_id, currency) for m in checked_spec["measures"]
    ]
    group = (
        _compile_group(checked_spec["group_by"], source, visible, viewer_id, locale)
        if checked_spec["group_by"]
        else None
    )
    combine = _compile_combine(kind, checked_spec["combine"], checked_spec["target"], measures)
    return Plan(
        kind=kind,
        source=source,
        measures=measures,
        group=group,
        combine=combine,
        sort=checked_spec["sort"],
        now=now,
        locale=locale,
        viewer_id=viewer_id,
        currency=currency,
    )


def apply_filters(scoped_rows, source, trees, *, currency=None):
    """Apply every filter tree to `scoped_rows` and return `(deduped_items_qs, ignored)`."""
    if not isinstance(scoped_rows, Scoped):
        raise TypeError("compile requires a Scoped queryset from projectzero.org.access.scoped")
    qs = scoped_rows.queryset
    ignored = []
    filtered = False
    for each in trees:
        if not each:
            continue
        try:
            qs, dropped = source.apply_filter(qs, each, scoped_rows.viewer_id)
        except Invalid as error:
            raise CardProblem("bad_spec") from error
        filtered = True
        for key in dropped:
            if key not in ignored:
                ignored.append(key)
    # Semi-join back onto the scoped queryset so M2M filter joins (e.g. label_id__in) never duplicate an item row.
    if filtered:
        qs = scoped_rows.queryset.filter(pk__in=qs.values("pk"))
    # Currency belongs to the saved card. An OR or NOT in a dashboard or visit filter cannot change it.
    if source.name == "project_budgets":
        if not currency:
            raise CardProblem("bad_spec")
        qs = qs.filter(currency=currency)
    return qs, ignored


def execute(scoped_rows, plan, trees, *, scope_notice, options=None, month=None, window=None):
    """Run `plan` against `scoped_rows` and build the `Result` dict. A `window` of `lens` keeps the rows of its days."""
    if not isinstance(scoped_rows, Scoped):
        raise TypeError("compile requires a Scoped queryset from projectzero.org.access.scoped")
    items_qs, ignored = apply_filters(scoped_rows, plan.source, trees, currency=plan.currency)
    extra = {}
    every_day = items_qs
    if window:
        items_qs = comparison.within(every_day, plan, window.key, window.first, window.last)
        extra["period"] = {"date_key": window.key, "from": window.first.isoformat(), "to": window.last.isoformat()}
    before = window and window.before and comparison.within(every_day, plan, window.key, *window.before)
    if plan.kind == "calendar":
        try:
            first, last = kinds_more.month_range(month, plan.now)
        except ValueError:
            raise CardProblem("bad_spec") from None
        items_qs = plan.group.annotate(items_qs, "_day").filter(_day__range=(first, last))
        extra |= {"from": first.isoformat(), "to": last.isoformat()}
    try:
        with _statement_timeout(STATEMENT_TIMEOUT_MS):
            if plan.kind == "task_list":
                extra |= {"rows": kinds_more.task_rows(items_qs, plan, options), "columns": options["columns"]}
            if before is not None:
                previous = _format_total(_run_total(before, plan), plan)
                earlier_rows = _run_groups(before, plan) if _has_no_gaps(plan) else []
            if window and window.line:
                extra["trend"] = _small_line(every_day, plan, window)
            total_row = _run_total(items_qs, plan)
            group_rows = _run_groups(items_qs, plan) if plan.group else []
    except OperationalError as error:
        if _is_timeout(error):
            raise CardProblem("too_slow") from None
        raise

    if plan.source.name == "request_ratings":
        # Withholding a small group alone would leave its values recoverable by subtraction.
        if any(row["_rated"] < MIN_RATINGS for row in (total_row, *group_rows)):
            raise CardProblem("too_few_ratings")
        extra["report_note"] = i18n.t(
            "dashboards.feedback.sample", plan.locale, rated=total_row["_rated"], total=total_row["_count"]
        )
    if total_row.get("_unpriced"):
        extra["report_note"] = i18n.t("dashboards.budget.unpriced", plan.locale, count=total_row["_unpriced"])
    total = _format_total(total_row, plan)
    if before is not None:
        extra["comparison"] = comparison.described(window, previous) | {
            "changes": comparison.changes(total, previous, plan.combine is not None)
        }
    groups, truncated = _format_groups(group_rows, plan)
    if _has_no_gaps(plan):
        groups = _whole_line(groups, plan, window and (window.first, window.last))
        if before is not None:
            earlier = _whole_line(_format_groups(earlier_rows, plan)[0], plan, window.before)
            for group, same in zip(groups, earlier, strict=False):
                group["previous"] = same["values"]
    if plan.kind == "calendar":
        extra["days"] = {group["key"]: group["values"][0] for group in groups}
    elif plan.kind == "task_list":
        extra["more"] = total["count"] > len(extra["rows"])
    elif plan.kind == "goal":
        extra["share"] = kinds_more.share(total["values"][0], options["target"])
    result = {
        **extra,
        "computed_at": _iso(plan.now),
        "kind": plan.kind,
        "measures": [{"label": m.label, "fn": m.fn, "unit": m.unit} for m in plan.measures],
        "combined": {"op": plan.combine.op, "unit": plan.combine.unit} if plan.combine else None,
        "groups": groups,
        "total": total,
        "truncated": truncated,
        "scope_notice": scope_notice,
        "ignored": ignored,
        "error": None,
    }
    # The PDF table header must use the same access-checked field as its rows.
    if plan.kind in ("table", "calendar") and plan.group and (field := plan.group.field):
        result["group_label"] = i18n.label(field.name_en, field.name_ar, plan.locale)
    return result


def filter_group(items_qs, plan, group):
    """Narrow `items_qs` to rows matching one group key (for drill-down)."""
    if group is None:
        return items_qs
    if plan.group is None:
        return items_qs.none()
    parsed = None if group == "None" else _parse_group_value(group, plan.group.key_type)
    if parsed is _BAD_GROUP:
        return items_qs.none()
    if plan.group.match is not None:
        matched = plan.group.match(items_qs, parsed)
    else:
        matched = plan.group.annotate(items_qs, "_grp").filter(_grp=parsed)
    return items_qs.filter(pk__in=matched.values("pk"))


_BAD_GROUP = object()


def filter_empty(items_qs, plan):
    """Narrow `items_qs` to rows without a value for the first measure."""
    if not plan.measures or plan.measures[0].fn == "count":
        return items_qs.none()
    return items_qs.annotate(_m0=plan.measures[0].expression).filter(_m0__isnull=True)


def _parse_group_value(raw, key_type):
    try:
        if key_type == "uuid":
            return UUID(str(raw))
        if key_type == "date":
            return date.fromisoformat(str(raw))
        if key_type == "bool":
            if raw in (True, "true", "True"):
                return True
            if raw in (False, "false", "False"):
                return False
            return _BAD_GROUP
        if key_type == "int":
            return int(raw)
        return str(raw)
    except (TypeError, ValueError):
        return _BAD_GROUP


def _load_visible(checked_spec, source, viewer_id):
    uses_custom = any(spec.CUSTOM.match(m.get("key") or "") for m in checked_spec["measures"])
    group_key = (checked_spec.get("group_by") or {}).get("key") or ""
    if spec.CUSTOM.match(group_key):
        uses_custom = True
    if not uses_custom:
        return {}
    if not source.custom_fields:
        raise CardProblem("bad_spec")
    loader = source.visible_fields or field_access.visible_everywhere
    return loader(viewer_id)


def _custom_field(key, visible):
    field_id = key.removeprefix("customproperty_")
    field = visible.get(field_id)
    if field is None:
        raise CardProblem("field_unavailable")
    return field


def _field_currency(field):
    if field.type == "formula":
        _, _, currency = str((field.config or {}).get("result_type", "")).partition(":")
        return currency or OrgSettings.get().currency
    return (field.config or {}).get("currency") or OrgSettings.get().currency


def _compile_measure(measure, source, visible, locale, now, viewer_id, currency):
    fn = measure["fn"]
    if fn == "count":
        label = i18n.t(source.count_label_key, locale)
        return CompiledMeasure(fn="count", label=label, unit=None, is_money=False)

    key = measure["key"]
    if spec.CUSTOM.match(key):
        field = _custom_field(key, visible)
        stored = fields.stored_type(field.type, field.config)
        if stored not in CUSTOM_MEASURE_TYPES:
            raise CardProblem("bad_spec")
        is_money = stored == "money"
        unit = _field_currency(field) if is_money else None
        field_label = i18n.label(field.name_en, field.name_ar, locale)
        label = i18n.t(f"dashboards.fn.{fn}", locale, field=field_label)
        expr = Subquery(
            values.for_outer(field.id, outer=source.outer_ref).filter(position=0).values("value_number")[:1],
            output_field=_VALUE_NUMBER_FIELD,
        )
        return CompiledMeasure(
            fn=fn,
            label=label,
            unit=unit,
            is_money=is_money,
            expression=expr,
            number_field=field.id if source.name == "work_items" else None,
        )

    built_in = source.measures.get(key)
    if built_in is None:
        raise CardProblem("bad_spec")
    field_label = i18n.t(built_in.label_key, locale) if built_in.label_key else key
    label = i18n.t(f"dashboards.fn.{fn}", locale, field=field_label)
    return CompiledMeasure(
        fn=fn,
        label=label,
        unit=currency if built_in.money else built_in.unit,
        is_money=built_in.money,
        expression=built_in.expression(now, viewer_id),
    )


def _compile_group(group_by, source, visible, viewer_id, locale):
    key, bucket = group_by["key"], group_by.get("bucket")
    if spec.CUSTOM.match(key):
        field = _custom_field(key, visible)
        stored = fields.stored_type(field.type, field.config)
        if stored in CUSTOM_GROUP_TYPES:
            if bucket is not None:
                raise CardProblem("bad_spec")
            key_type = {"checkbox": "bool", "rating": "int"}.get(stored, "uuid")
            return CompiledGroup(
                key=key,
                bucket=None,
                key_type=key_type,
                annotate=_custom_group_annotator(field, stored, None, source),
                field=field,
                stored_type=stored,
            )
        if stored in CUSTOM_DATE_TYPES:
            if bucket is None:
                raise CardProblem("bad_spec")
            return CompiledGroup(
                key=key,
                bucket=bucket,
                key_type="date",
                annotate=_custom_group_annotator(field, stored, bucket, source),
                field=field,
                stored_type=stored,
            )
        raise CardProblem("bad_spec")

    if key in source.dates:
        if bucket is None:
            raise CardProblem("bad_spec")
        date_def = source.dates[key]
        zone, week_starts = buckets.settings_clock()

        def annotate_date(qs, alias):
            expr = buckets.truncate(
                date_def.expression(), bucket, instants=date_def.instants, zone=zone, week_starts=week_starts
            )
            return qs.annotate(**{alias: expr})

        return CompiledGroup(key=key, bucket=bucket, key_type="date", annotate=annotate_date)

    group_def = source.groups.get(key)
    if group_def is None or bucket is not None:
        raise CardProblem("bad_spec")
    if not group_def.viewer_aware:
        return CompiledGroup(
            key=key, bucket=None, key_type=group_def.key_type, annotate=group_def.annotate, match=group_def.match
        )

    def annotate_viewer(qs, alias):
        return group_def.annotate(qs, alias, viewer_id, locale)

    def match_viewer(qs, value):
        return group_def.match(qs, value, viewer_id, locale)

    return CompiledGroup(
        key=key,
        bucket=None,
        key_type=group_def.key_type,
        annotate=annotate_viewer,
        match=match_viewer if group_def.match else None,
    )


def _custom_group_annotator(field, stored, bucket, source):
    zone, week_starts = buckets.settings_clock() if bucket else (None, None)
    group_fn = source.custom_group or values.group_key

    def annotate(qs, alias):
        raw_alias = f"pz_raw_{field.id}" if bucket else f"{alias}_{field.id}"
        qs = group_fn(qs, field.id, stored, raw_alias)
        if bucket:
            expr = buckets.truncate(
                F(raw_alias), bucket, instants=(stored == "datetime"), zone=zone, week_starts=week_starts
            )
            return qs.annotate(**{alias: expr})
        return qs.annotate(**{alias: F(raw_alias)})

    return annotate


def _compile_combine(kind, op, target, measures):
    if kind == "progress" and target is not None:
        return CompiledCombine(op="divide", unit=None, is_money=False, target=Decimal(str(target)))
    if not op:
        return None
    first, second = measures[0], measures[1]
    if first.is_money and second.is_money:
        if op == "multiply":
            raise CardProblem("bad_spec")
        if first.unit != second.unit:
            raise CardProblem("mixed_currencies")
        if op == "divide":
            return CompiledCombine(op=op, unit=None, is_money=False)
        return CompiledCombine(op=op, unit=first.unit, is_money=True)
    if op in ("add", "subtract"):
        if first.unit != second.unit:
            raise CardProblem("bad_spec")
        return CompiledCombine(op=op, unit=first.unit, is_money=first.is_money)
    if op == "multiply":
        if first.is_money and second.unit is None:
            return CompiledCombine(op=op, unit=first.unit, is_money=True)
        if second.is_money and first.unit is None:
            return CompiledCombine(op=op, unit=second.unit, is_money=True)
        unit = first.unit if second.unit is None else second.unit if first.unit is None else None
        return CompiledCombine(op=op, unit=unit, is_money=False)
    # divide
    if first.is_money and second.unit is None:
        return CompiledCombine(op=op, unit=first.unit, is_money=True)
    unit = None if first.unit == second.unit else (first.unit if second.unit is None else None)
    return CompiledCombine(op=op, unit=unit, is_money=False)


def _annotate_measures(qs, plan):
    annotations, joined = {}, {}
    for idx, measure in enumerate(plan.measures):
        if measure.fn == "count":
            continue
        expr = measure.expression
        if field_id := measure.number_field:
            # Both the measure and the empty count read the same joined column.
            if field_id not in joined:
                alias = f"pz_measure_{idx}"
                qs = values.with_number(qs, field_id, alias)
                joined[field_id] = F(f"{alias}__value_number")
            expr = joined[field_id]
        annotations[f"_m{idx}"] = expr
    return qs.annotate(**annotations) if annotations else qs


def _aggregates(plan, *, include_count=False):
    aggs = {"_count": Count("pk")} if include_count else {}
    if plan.source.name == "request_ratings":
        aggs["_rated"] = Count("service_score")
    if include_count and plan.source.name == "project_budgets":
        aggs["_unpriced"] = Sum("unpriced_entries")
    keyed = []
    for idx, measure in enumerate(plan.measures):
        if measure.fn == "count":
            aggs[f"_v{idx}"] = Count("pk")
        else:
            col = f"_m{idx}"
            keyed.append(col)
            aggs[f"_v{idx}"] = _AGG_FN[measure.fn](col)
    if keyed:
        missing = Q(**{f"{keyed[0]}__isnull": True})
        for col in keyed[1:]:
            missing |= Q(**{f"{col}__isnull": True})
        aggs["_empty"] = Count("pk", filter=missing)
    return aggs


def _run_total(items_qs, plan):
    qs = _annotate_measures(items_qs, plan).order_by()
    return qs.aggregate(**_aggregates(plan, include_count=True))


def _run_groups(items_qs, plan):
    qs = plan.group.annotate(items_qs, "_grp")
    qs = _annotate_measures(qs, plan).order_by()
    return list(qs.values("_grp").annotate(**_aggregates(plan)))


def _raw_values(row, plan):
    raw = []
    for idx, measure in enumerate(plan.measures):
        val = row.get(f"_v{idx}")
        if measure.fn == "count":
            raw.append(int(val or 0))
        elif val is None:
            raw.append(None)
        else:
            raw.append(val if isinstance(val, Decimal) else Decimal(str(val)))
    return raw


def _combine_raw(raw_values, combine):
    if combine is None:
        return None
    if combine.target is not None:
        first = raw_values[0]
        if first is None or combine.target == 0:
            return None
        return Decimal(first) / combine.target
    first, second = raw_values[0], raw_values[1]
    if first is None or second is None:
        return None
    a, b = Decimal(first), Decimal(second)
    if combine.op == "add":
        return a + b
    if combine.op == "subtract":
        return a - b
    if combine.op == "multiply":
        return a * b
    if combine.op == "divide":
        return None if b == 0 else a / b
    return None


def _format_decimal(value, *, is_money, currency):
    if value is None:
        return None
    if is_money:
        places = money.decimals(currency)
        quant = Decimal(1) if places == 0 else Decimal(10) ** -places
        rounded = value.quantize(quant, rounding=ROUND_HALF_UP)
        if rounded == 0:
            rounded = Decimal(0).quantize(quant)
        return f"{rounded:.{places}f}"
    rounded = value.quantize(_PLAIN_QUANT, rounding=ROUND_HALF_UP)
    if rounded == 0:
        return "0"
    return f"{rounded.normalize():f}"


def _format_measure_value(raw, measure):
    if measure.fn == "count":
        return int(raw)
    return _format_decimal(raw, is_money=measure.is_money, currency=measure.unit)


def _format_total(row, plan):
    raw = _raw_values(row, plan)
    combined_raw = _combine_raw(raw, plan.combine)
    return {
        "values": [_format_measure_value(v, m) for v, m in zip(raw, plan.measures, strict=True)],
        "combined": _format_decimal(
            combined_raw,
            is_money=bool(plan.combine and plan.combine.is_money),
            currency=plan.combine.unit if plan.combine else None,
        ),
        "empty_count": int(row.get("_empty") or 0),
        "count": int(row.get("_count") or 0),
    }


def _format_groups(rows, plan):
    if not rows:
        return [], False
    entries = []
    for row in rows:
        raw_key = row["_grp"]
        raw = _raw_values(row, plan)
        combined_raw = _combine_raw(raw, plan.combine)
        sort_val = combined_raw if plan.combine else (Decimal(raw[0]) if raw[0] is not None else None)
        entries.append((raw_key, raw, combined_raw, sort_val, int(row.get("_empty") or 0)))

    if plan.sort == "label":
        resolved = _resolve_labels([e[0] for e in entries], plan)
        entries.sort(key=lambda e: (e[0] is None, resolved[e[0]][0].lower(), str(e[0] or "")))
        truncated = len(entries) > MAX_GROUPS
        # Of too many days, weeks or months the latest ones are of interest.
        entries = entries[-MAX_GROUPS:] if plan.group.bucket else entries[:MAX_GROUPS]
    else:
        descending = plan.sort == "value_desc"
        entries.sort(
            key=lambda e: (
                e[3] is None,
                -e[3] if (descending and e[3] is not None) else (e[3] or Decimal(0)),
                e[0] is None,
                str(e[0] or ""),
            )
        )
        truncated = len(entries) > MAX_GROUPS
        entries = entries[:MAX_GROUPS]
        resolved = _resolve_labels([e[0] for e in entries], plan)

    groups = []
    for raw_key, raw, combined_raw, _sort_val, empty_count in entries:
        label, color = resolved[raw_key]
        groups.append(
            {
                "key": _serialize_key(raw_key, plan.group),
                "label": label,
                "color": color,
                "values": [_format_measure_value(v, m) for v, m in zip(raw, plan.measures, strict=True)],
                "combined": _format_decimal(
                    combined_raw,
                    is_money=bool(plan.combine and plan.combine.is_money),
                    currency=plan.combine.unit if plan.combine else None,
                ),
                "empty_count": empty_count,
            }
        )
    return groups, truncated


#: A line over fewer periods than this starts earlier, with zeros.
FEWEST_STEPS = 8


def _has_no_gaps(plan):
    """History starts on some day, so only its own source knows which of its days are empty."""
    return (
        plan.kind == "line"
        and bool(plan.group.bucket)
        and not plan.combine
        and plan.source.name not in spec.HISTORY_SOURCES
        and all(measure.fn in ADDS_UP for measure in plan.measures)
    )


def _whole_line(groups, plan, ends):
    """The groups with every period between them. One in which nothing happened is a zero on the line and not a gap."""
    known = {group["key"]: group for group in groups if group["key"]}
    if not (known or ends):
        return groups
    if ends:
        zone, week_starts = buckets.settings_clock()
        first, last = ends
        if plan.group.key not in spec.PLANNED:
            # What has not happened yet is not a zero.
            last = max(first, min(last, plan.now.astimezone(zone).date()))
    else:
        first, last = date.fromisoformat(min(known)), date.fromisoformat(max(known))
        week_starts = first.weekday()
        # One lonely dot says nothing. Before the first of them there were none, which is worth seeing.
        first = min(first, buckets.back(last, plan.group.bucket, FEWEST_STEPS - 1))
    days = buckets.starts(first, last, plan.group.bucket, week_starts, most=MAX_GROUPS)
    if days is None:
        return groups
    empty = [_nothing(measure) for measure in plan.measures]
    whole = [
        known.pop(key, None)
        or {"key": key, "label": key, "color": None, "values": empty, "combined": None, "empty_count": 0}
        for key in (day.isoformat() for day in days)
    ]
    return [*whole, *known.values(), *(group for group in groups if group["key"] is None)]


def _nothing(measure):
    return _format_measure_value(Decimal(0), measure) if measure.fn in ADDS_UP else None


def _small_line(rows, plan, window):
    """One value for each period of `window.line`, in one query."""
    period = Case(
        *(When(_pz_day__range=ends, then=DbValue(number)) for number, ends in enumerate(window.line)),
        output_field=IntegerField(),
    )
    group = CompiledGroup(
        key="", bucket=None, key_type="int", annotate=lambda qs, alias: qs.annotate(**{alias: period})
    )
    days = comparison.dated(rows, plan, window.key).filter(_pz_day__range=(window.line[0][0], window.line[-1][1]))
    found = {row["_grp"]: _format_total(row, plan) for row in _run_groups(days, replace(plan, group=group))}
    empty = None if plan.combine else _nothing(plan.measures[0])
    line = []
    for number, (first, last) in enumerate(window.line):
        total = found.get(number)
        value = empty if total is None else total["combined"] if plan.combine else total["values"][0]
        line.append({"from": first.isoformat(), "to": last.isoformat(), "value": value})
    return line


def _serialize_key(raw_key, group):
    if raw_key is None:
        return None
    if group.bucket:
        return buckets.key_of(raw_key)
    if group.key_type == "bool":
        return "true" if raw_key else "false"
    return str(raw_key)


def _resolve_labels(raw_keys, plan):
    group = plan.group
    locale = plan.locale
    names = i18n.catalogue(locale, "dashboards")
    none_label = names.get("none.date" if group.bucket else f"none.{group.key}") or names["none"]
    result = {None: (none_label, None)}
    non_null = [k for k in raw_keys if k is not None]
    if not non_null:
        return result

    if group.bucket:
        for k in non_null:
            text = buckets.key_of(k)
            result[k] = (text, None)
        return result

    if group.field is not None:
        stored = group.stored_type
        if stored in ("dropdown", "labels"):
            by_id = {
                opt.id: (i18n.label(opt.name_en, opt.name_ar, locale), opt.color or None)
                for opt in group.field.options.all()
            }
            for k in non_null:
                result[k] = by_id.get(k, (str(k), None))
        elif stored == "person":
            by_id = dict(User.objects.filter(id__in=non_null).values_list("id", "display_name"))
            for k in non_null:
                result[k] = (by_id.get(k, str(k)), None)
        elif stored == "checkbox":
            yes_label, no_label = i18n.t("dashboards.yes", locale), i18n.t("dashboards.no", locale)
            for k in non_null:
                result[k] = (yes_label if k else no_label, None)
        elif stored == "rating":
            for k in non_null:
                result[k] = (str(k), None)
        return result

    found = plan.source.labels(group.key, non_null, plan.viewer_id, locale)
    for k in non_null:
        result[k] = found.get(k, (str(k), None))
    return result


@contextmanager
def _statement_timeout(timeout_ms):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('statement_timeout')")
            previous = cursor.fetchone()[0]
            # Postgres would compile such a query first, which takes seconds and saves nothing.
            limits = "SELECT set_config('statement_timeout', %s, true), set_config('jit', 'off', true)"
            cursor.execute(limits, [str(int(timeout_ms))])
        yield
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('statement_timeout', %s, true)", [previous])


def _is_timeout(error):
    cause = error.__cause__
    sqlstate = getattr(cause, "sqlstate", None) or getattr(cause, "pgcode", None)
    return sqlstate == "57014" or "statement timeout" in str(error).lower()


def _iso(moment):
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
