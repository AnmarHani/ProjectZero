# SPDX-License-Identifier: AGPL-3.0-only

"""What a card shows, as the web sends it. Whether a custom field exists and may be seen is not asked here: a field can
disappear after a card was saved, and the card then explains itself when it is computed."""

import json
import re

from orgdesk.core.errors import Invalid

KINDS = ("number", "bar", "line", "pie", "table", "progress", "text")
FUNCTIONS = ("count", "sum", "avg", "median", "min", "max")
SOURCES = ("work_items", "requests")
COMBINE = ("divide", "subtract", "add", "multiply")
BUCKETS = ("day", "week", "month", "quarter", "year")
SORTS = ("value_desc", "value_asc", "label")
LONGEST_TEXT = 5_000
LONGEST_TREE = 20_000

# The built-in keys of each source that the card compiler knows: to group by, to group by with a bucket, to measure.
GROUPS = {
    "work_items": {
        *("state_id", "state__group", "priority", "project_id", "assignees__id", "labels__id", "created_by"),
        *("cycle_id", "issue_module__module_id", "type_id"),
    },
    "requests": {"department", "type", "status", "requester", "priority", "assignees__id"},
}
DATES = {
    "work_items": {"created_at", "completed_at", "start_date", "target_date"},
    "requests": {"submitted_at", "opened_at", "resolved_at", "closed_at"},
}
MEASURES = {
    "work_items": {"time_to_complete_hours", "age_days"},
    "requests": {"time_to_resolve_hours", "time_to_open_hours"},
}
CUSTOM = re.compile(r"^customproperty_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

_DATA_KEYS = ("source", "measures", "combine", "group_by", "filters", "sort", "target")


def check(kind, spec):
    """The spec with every key the kind has, or `422 invalid_card` with the `path` and `code` of the first problem."""
    if kind not in KINDS:
        raise _bad("kind", "invalid_choice")
    _object(spec, "spec", ("text",) if kind == "text" else _DATA_KEYS)
    if kind == "text":
        text = _required(spec, "text")
        if not isinstance(text, str):
            raise _bad("spec.text", "invalid")
        if len(text) > LONGEST_TEXT:
            raise _bad("spec.text", "max_length")
        return {"text": text}

    source = _required(spec, "source")
    if source not in SOURCES:
        raise _bad("spec.source", "invalid_choice")
    measures = _required(spec, "measures")
    if not isinstance(measures, list):
        raise _bad("spec.measures", "invalid")
    measures = [_measure(source, measure, f"spec.measures.{number}") for number, measure in enumerate(measures)]
    group_by = _group_by(source, spec.get("group_by"))
    target = spec.get("target")
    if target is not None and (isinstance(target, bool) or not isinstance(target, int | float)):
        raise _bad("spec.target", "invalid")

    if not 1 <= len(measures) <= (1 if kind == "pie" else 2):
        raise _bad("spec.measures", "measure_count")
    combine = spec.get("combine")
    if combine is not None and combine not in COMBINE:
        raise _bad("spec.combine", "invalid_choice")
    if combine and len(measures) == 1:
        raise _bad("spec.combine", "combine_needs_two")
    if kind in ("number", "progress") and group_by:
        raise _bad("spec.group_by", "not_for_kind")
    if kind not in ("number", "progress") and not group_by:
        raise _bad("spec.group_by", "required")
    if target is not None and kind != "progress":
        raise _bad("spec.target", "not_for_kind")
    if kind == "progress" and (len(measures) == 2) == (target is not None):
        raise _bad("spec.target", "progress_needs_target")
    sort = spec.get("sort") or ("label" if kind == "line" else "value_desc")
    if sort not in SORTS:
        raise _bad("spec.sort", "invalid_choice")
    return {
        "source": source,
        "measures": measures,
        "combine": combine,
        "group_by": group_by,
        "filters": _tree({} if spec.get("filters") is None else spec["filters"]),
        "sort": sort,
        "target": target,
    }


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
    return {"fn": fn, "key": _key(_required(measure, "key", path), MEASURES[source], f"{path}.key")}


def _group_by(source, group_by):
    if group_by is None:
        return None
    path = "spec.group_by"
    _object(group_by, path, ("key", "bucket"))
    key = _key(_required(group_by, "key", path), GROUPS[source] | DATES[source], f"{path}.key")
    bucket = group_by.get("bucket")
    if bucket is not None and bucket not in BUCKETS:
        raise _bad(f"{path}.bucket", "invalid_choice")
    # Whether a custom field holds dates is known only to the compiler, which may know the field.
    if not CUSTOM.match(key) and (key in DATES[source]) != (bucket is not None):
        raise _bad(f"{path}.bucket", "bucket_required" if bucket is None else "not_a_date")
    return {"key": key, "bucket": bucket}


def _key(key, built_in, path):
    if not isinstance(key, str) or not (CUSTOM.match(key) or key in built_in):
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
