# SPDX-License-Identifier: AGPL-3.0-only

"""What a card shows, as the web sends it. Whether a custom field exists and may be seen is not asked here: a field can
disappear after a card was saved, and the card then explains itself when it is computed."""

import json
import re

from projectzero.core.errors import Invalid

PLANNING = ("timeline", "workload")
KINDS = (
    *("number", "bar", "line", "pie", "table", "progress", "text", "group", "task_list", "calendar", "goal"),
    *PLANNING,
)
FUNCTIONS = ("count", "sum", "avg", "median", "min", "max")
ITEM_SOURCES = ("work_items", "requests")
LIST_SOURCES = (*ITEM_SOURCES, "approval_steps")
HISTORY_SOURCES = ("cycle_history", "status_history")
SOURCES = (
    *LIST_SOURCES,
    *HISTORY_SOURCES,
    "time_entries",
    "meetings",
    "pending_approvals",
    "project_budgets",
    "availability",
    "service_targets",
    "request_ratings",
    "form_answers",
)
# These have no list and no calendar.
ONLY_FIGURES = ("project_budgets", "availability", "service_targets", "request_ratings", "form_answers")
COMBINE = ("divide", "subtract", "add", "multiply")
BUCKETS = ("day", "week", "month", "quarter", "year")
SORTS = ("value_desc", "value_asc", "label")
LONGEST_TEXT = 5_000
LONGEST_TREE = 20_000

# The built-in keys of each source that the card compiler knows: to group by, to group by with a bucket, to measure.
GROUPS = {
    "form_answers": {"form"},
    "service_targets": {"department", "target_kind", "target_state"},
    "request_ratings": {"department", "rating"},
    "availability": {"calendar_id"},
    "project_budgets": {"project_id", "client"},
    "cycle_history": {"cycle_id", "project_id"},
    "status_history": {"state_id", "project_id"},
    "pending_approvals": {"department"},
    "approval_steps": {
        "department",
        "approval_state",
        "approval_target_state",
        "approval_step_name",
        "approver",
        "approver_department",
    },
    "meetings": {"meeting_origin"},
    "time_entries": {"user_id", "project_id", "client"},
    "work_items": {
        *("state_id", "state__group", "priority", "project_id", "assignees__id", "labels__id", "created_by"),
        *("cycle_id", "issue_module__module_id", "type_id", "client"),
    },
    "requests": {
        "department",
        "type",
        "status",
        "requester",
        "priority",
        "assignees__id",
        "approval_outcome",
        "team",
    },
}
DATES = {
    "form_answers": {"answered_on"},
    "service_targets": {"target_start", "target_due", "target_completed"},
    "request_ratings": {"resolved_at"},
    "availability": set(),
    "project_budgets": {"budget_updated_at"},
    "cycle_history": {"snapshot_day"},
    "status_history": {"entered_at"},
    "pending_approvals": {"waiting_since"},
    "approval_steps": {"waiting_since", "approval_decided_at", "approval_due_at"},
    "meetings": {"starts_at"},
    "time_entries": {"entry_date"},
    "work_items": {"created_at", "completed_at", "start_date", "target_date"},
    "requests": {"submitted_at", "opened_at", "resolved_at", "closed_at"},
}
# Dates that people plan ahead: a period of them is compared whole, and a line of them runs into the future.
PLANNED = {"start_date", "target_date", "starts_at", "approval_due_at", "target_due"}
MEASURES = {
    "form_answers": {"answer_score", "fill_minutes"},
    "service_targets": {"target_minutes", "met_targets", "hours_over_target"},
    "request_ratings": {"rating_score", "rated_requests"},
    "availability": {"booked_hours", "free_hours", "open_assignments"},
    "project_budgets": {"budget_amount", "spent_amount", "expense_amount", "unpriced_entries"},
    "cycle_history": {"completed_days"},
    "status_history": {"status_hours"},
    "pending_approvals": {"waiting_hours"},
    "approval_steps": {"approval_elapsed_hours", "late_steps"},
    "meetings": {"meeting_hours"},
    "time_entries": {"logged_hours"},
    "work_items": {
        "time_to_complete_hours",
        "age_days",
        "logged_hours",
        "time_entries",
        "estimate_points",
        "estimated_hours",
        "completed_items",
        "overdue_items",
    },
    "requests": {
        "time_to_resolve_hours",
        "time_to_open_hours",
        "approval_wait_hours",
        "approved_hours",
        "approval_hours",
        "step_late",
    },
}
CUSTOM = re.compile(r"^customproperty_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

_DATA_KEYS = ("display", "source", "measures", "combine", "group_by", "filters", "sort", "target", "period")
# Which change of a number is good news. Without it, the measure decides.
GOOD = ("up", "down", "neither")


def check(kind, spec):
    """The spec with every key the kind has, or `422 invalid_card` with the `path` and `code` of the first problem."""
    if kind not in KINDS:
        raise _bad("kind", "invalid_choice")
    if kind in ("task_list", "calendar"):
        keys = ("limit", "columns", "sort") if kind == "task_list" else ("date_key",)
        _object(spec, "spec", ("source", "filters", *keys))
        source = _required(spec, "source")
        if source not in SOURCES or source in ONLY_FIGURES or (kind == "task_list" and source not in LIST_SOURCES):
            raise _bad("spec.source", "invalid_choice")
        body = {"source": source, "filters": _tree(spec.get("filters", {}))}
        if kind == "calendar":
            date_key = _required(spec, "date_key")
            if not isinstance(date_key, str) or (date_key not in DATES[source] and not _custom_key(source, date_key)):
                raise _bad("spec.date_key", "invalid_choice")
            return body | {"date_key": date_key}
        limit = spec.get("limit", 10)
        if type(limit) is not int or not 5 <= limit <= 50:
            raise _bad("spec.limit", "invalid")
        columns = spec.get("columns", ["ref", "name", "status", "due"])
        if (
            not isinstance(columns, list)
            or not columns
            or not all(k in ("ref", "name", "place", "status", "assignees", "due") for k in columns)
            or len(set(columns)) != len(columns)
        ):
            raise _bad("spec.columns", "invalid")
        sort = spec.get("sort", "due")
        if sort not in ("due", "newest", "oldest"):
            raise _bad("spec.sort", "invalid_choice")
        return body | {"limit": limit, "columns": columns, "sort": sort}
    if kind in PLANNING:
        return _planning(kind, spec)
    if kind == "group":
        _object(spec, "spec", ("members",))
        members = _required(spec, "members")
        if not isinstance(members, list) or not all(isinstance(member, str) for member in members):
            raise _bad("spec.members", "invalid")
        if len(set(members)) != len(members):
            raise _bad("spec.members", "duplicate")
        return {"members": members}

    allowed = (*_DATA_KEYS, "compare", "good") if kind == "number" else _DATA_KEYS
    if isinstance(spec, dict) and spec.get("source") == "project_budgets":
        allowed = (*_DATA_KEYS, "currency", "good") if kind == "number" else (*_DATA_KEYS, "currency")
        currency = _required(spec, "currency")
        if not isinstance(currency, str) or not re.fullmatch("[A-Z]{3}", currency):
            raise _bad("spec.currency", "invalid")
    _object(spec, "spec", ("text",) if kind == "text" else allowed)
    if kind == "text":
        text = _required(spec, "text")
        if not isinstance(text, str):
            raise _bad("spec.text", "invalid")
        if len(text) > LONGEST_TEXT:
            raise _bad("spec.text", "max_length")
        return {"text": text}

    source = _required(spec, "source")
    if source not in SOURCES or (source == "availability" and kind == "line"):
        raise _bad("spec.source", "invalid_choice")
    if "compare" in spec:
        if source == "request_ratings":
            raise _bad("spec.compare", "not_for_kind")
        compare = spec["compare"]
        _object(compare, "spec.compare", ("date_key", "days"))
        date_key = _required(compare, "date_key", "spec.compare")
        if not isinstance(date_key, str) or date_key not in DATES[source]:
            raise _bad("spec.compare.date_key", "invalid_choice")
        days = _required(compare, "days", "spec.compare")
        if type(days) is not int or days not in (7, 30, 90):
            raise _bad("spec.compare.days", "invalid_choice")
    # The date by which it follows a period that is chosen above the board; "" for one that never does.
    period = spec.get("period")
    if period is not None and (not isinstance(period, str) or period and period not in DATES[source]):
        raise _bad("spec.period", "invalid_choice")
    if spec.get("good") is not None and spec["good"] not in GOOD:
        raise _bad("spec.good", "invalid_choice")
    measures = _measures(source, spec)
    group_by = _group_by(source, spec.get("group_by"))
    target = spec.get("target")
    if target is not None and (isinstance(target, bool) or not isinstance(target, int | float)):
        raise _bad("spec.target", "invalid")

    if not 1 <= len(measures) <= (1 if kind in ("pie", "goal") else 2):
        raise _bad("spec.measures", "measure_count")
    combine = spec.get("combine")
    if combine is not None and combine not in COMBINE:
        raise _bad("spec.combine", "invalid_choice")
    if combine and len(measures) == 1:
        raise _bad("spec.combine", "combine_needs_two")
    if kind in ("number", "progress", "goal") and group_by:
        raise _bad("spec.group_by", "not_for_kind")
    if kind not in ("number", "progress", "goal") and not group_by:
        raise _bad("spec.group_by", "required")
    if kind == "goal" and (target is None or not 0 < target < float("inf")):
        raise _bad("spec.target", "invalid")
    if target is not None and kind not in ("progress", "goal"):
        raise _bad("spec.target", "not_for_kind")
    if kind == "progress" and (len(measures) == 2) == (target is not None):
        raise _bad("spec.target", "progress_needs_target")
    display = spec.get("display")
    if display is not None:
        choices = {"bar": ("ranked",), "pie": ("pie", "battery")}
        if display not in choices.get(kind, ()):
            raise _bad("spec.display", "invalid_choice")
        if display == "battery" and measures[0]["fn"] not in ("count", "sum"):
            raise _bad("spec.display", "not_for_kind")
    sort = spec.get("sort") or ("label" if kind == "line" else "value_desc")
    if sort not in SORTS:
        raise _bad("spec.sort", "invalid_choice")
    return {
        "source": source,
        "measures": measures,
        **({"currency": spec["currency"]} if source == "project_budgets" else {}),
        **({"compare": spec["compare"]} if "compare" in spec else {}),
        "combine": combine,
        "group_by": group_by,
        "filters": _tree({} if spec.get("filters") is None else spec["filters"]),
        "sort": sort,
        "target": target,
        **({"display": display} if display else {}),
        **({"period": period} if period is not None else {}),
        **({"good": spec["good"]} if spec.get("good") else {}),
    }


def _planning(kind, spec):
    """Timeline: projects or tasks over weeks. Workload: what people have to do in a week and what they can do."""
    keys = ("show", "limit") if kind == "timeline" else ("measures", "per_day")
    _object(spec, "spec", ("source", "filters", "weeks", *keys))
    source = _required(spec, "source")
    if source not in (("work_items",) if kind == "timeline" else ("work_items", "time_entries")):
        raise _bad("spec.source", "invalid_choice")
    fewest, most, usual = (4, 52, 12) if kind == "timeline" else (1, 12, 4)
    body = {
        "source": source,
        "filters": _tree({} if spec.get("filters") is None else spec["filters"]),
        "weeks": _whole(spec, "weeks", fewest, most, usual),
    }
    if kind == "timeline":
        show = spec.get("show", "projects")
        if show not in ("projects", "tasks"):
            raise _bad("spec.show", "invalid_choice")
        return body | {"show": show, "limit": _whole(spec, "limit", 5, 50, 12)}
    measures = _measures(source, spec)
    if len(measures) != 1:
        raise _bad("spec.measures", "measure_count")
    [measure] = measures
    counts = source == "work_items" and measure["fn"] == "count"
    adds = measure["fn"] == "sum" and (
        measure["key"] in ("estimate_points", "estimated_hours", "logged_hours") or CUSTOM.match(measure["key"])
    )
    if not counts and (not adds or (source == "work_items" and measure["key"] == "logged_hours")):
        raise _bad("spec.measures.0", "unknown_field")
    return body | {"measures": measures} | ({"per_day": _whole(spec, "per_day", 1, 20, 2)} if counts else {})


def _whole(spec, key, fewest, most, usual):
    value = spec.get(key, usual)
    if type(value) is not int or not fewest <= value <= most:
        raise _bad(f"spec.{key}", "invalid")
    return value


def _measures(source, spec):
    measures = _required(spec, "measures")
    if not isinstance(measures, list):
        raise _bad("spec.measures", "invalid")
    return [_measure(source, measure, f"spec.measures.{number}") for number, measure in enumerate(measures)]


def tree_problem(tree):
    """A filter tree is read by the filter engine. Here it only has to be an object of a size that can be stored."""
    if not isinstance(tree, dict):
        return "invalid"
    if len(json.dumps(tree, ensure_ascii=False)) > LONGEST_TREE:
        return "max_length"
    return None


def _tree(tree):
    if problem := tree_problem(tree):
        raise _bad("spec.filters", problem)
    return tree


def _measure(source, measure, path):
    _object(measure, path, ("fn", "key"))
    fn = _required(measure, "fn", path)
    if fn not in FUNCTIONS:
        raise _bad(f"{path}.fn", "invalid_choice")
    if fn == "count":
        if measure.get("key") is not None:
            raise _bad(f"{path}.key", "unknown_key")
        return {"fn": fn}
    return {"fn": fn, "key": _key(source, _required(measure, "key", path), MEASURES[source], f"{path}.key")}


def _group_by(source, group_by):
    if group_by is None:
        return None
    path = "spec.group_by"
    _object(group_by, path, ("key", "bucket"))
    key = _key(source, _required(group_by, "key", path), GROUPS[source] | DATES[source], f"{path}.key")
    bucket = group_by.get("bucket")
    if bucket is not None and bucket not in BUCKETS:
        raise _bad(f"{path}.bucket", "invalid_choice")
    # Whether a custom field holds dates is known only to the compiler, which may know the field.
    if not CUSTOM.match(key) and (key in DATES[source]) != (bucket is not None):
        raise _bad(f"{path}.bucket", "bucket_required" if bucket is None else "not_a_date")
    return {"key": key, "bucket": bucket}


def _custom_key(source, key):
    return source in ITEM_SOURCES and CUSTOM.fullmatch(key)


def _key(source, key, built_in, path):
    if not isinstance(key, str) or not (_custom_key(source, key) or key in built_in):
        raise _bad(path, "unknown_field")
    return key


def _object(value, path, allowed):
    if not isinstance(value, dict):
        raise _bad(path, "invalid")
    for key in value:
        if key not in allowed:
            raise _bad(f"{path}.{key}", "unknown_key")


def _required(value, key, path="spec"):
    if value.get(key) is None:
        raise _bad(f"{path}.{key}", "required")
    return value[key]


def _bad(path, code):
    return Invalid("invalid_card", {"path": path, "code": code}, message_key="dashboards.invalid_card")
