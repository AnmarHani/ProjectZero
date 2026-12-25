# SPDX-License-Identifier: AGPL-3.0-only

"""The title of a widget that nobody gave one, as a person says it: "Open tasks by status".

The page writes the same titles in `describe` of `apps/web/projectzero/dashboards/editor/spec.ts`. The two stay alike.
"""

import re

from projectzero.core import i18n

OPEN = {"backlog", "unstarted", "started", "blocked"}
OPEN_REQUEST = re.compile(r"(open|in_progress|waiting_for_requester)(,|$)")
UNIT = re.compile(r" \([^)]*\)$")


def _t(key, locale, **params):
    return i18n.t(f"dashboards_pdf.{key}", locale, **params)


def _conditions(node, found):
    """The conditions that everything in the widget meets, one for each field."""
    for key, value in (node or {}).items():
        if key == "and" and isinstance(value, list):
            for each in value:
                _conditions(each, found)
        elif isinstance(value, str):
            found[key] = value
    return found


def subject(spec):
    """What is counted: finished tasks, not work items whose state group is completed."""
    source, group = spec["source"], spec.get("group_by") or {}
    date = group["key"] if group.get("bucket") else (spec.get("compare") or {}).get("date_key", spec.get("period"))
    conditions = _conditions(spec.get("filters"), {})
    if source == "work_items":
        states = set(filter(None, conditions.get("state_group__in", "").split(",")))
        if states in ({"completed"}, {"blocked"}):
            return "finished_tasks" if states == {"completed"} else "blocked_tasks"
        if conditions.get("target_date__relative") == "before_today":
            return "late_tasks"
        if group.get("key") == "target_date":
            return "due_tasks"
        if len(states) > 1 and states <= OPEN:
            return "open_tasks"
        return {"completed_at": "finished_tasks", "created_at": "new_tasks"}.get(date, source)
    if source == "requests":
        if OPEN_REQUEST.match(conditions.get("status__in", "")):
            return "open_requests"
        return {"resolved_at": "resolved_requests", "submitted_at": "new_requests"}.get(date, source)
    return source


def _inside(text, locale):
    """English writes a name small inside a sentence. Arabic has no small letters."""
    return text if locale == "ar" else text[:1].lower() + text[1:]


def of(card, result, locale):
    """The names of custom fields come from the result, which holds only those that this reader may see."""
    spec, names = card.spec, i18n.catalogue(locale, "dashboards_pdf")

    def field(key):
        return UNIT.sub("", names[f"key.{key}"]) if f"key.{key}" in names else None

    if card.kind == "timeline":
        return _t(f"title.{spec['show']}", locale)
    if card.kind == "workload":
        return _t("title.logged" if spec["source"] == "time_entries" else "title.workload", locale)
    counted = _t(f"title.count.{subject(spec)}", locale)
    if card.kind == "task_list":
        return counted
    if card.kind == "calendar":
        date = result.get("group_label") or field(spec["date_key"]) or _t("field_gone", locale)
        return _t("calendar", locale, date=_inside(date, locale))
    parts = []
    for measure, made in zip(spec["measures"], result["measures"]):
        name = field(measure.get("key"))
        if measure["fn"] == "count":
            text = counted
        elif not name:
            text = made["label"]
        elif measure["fn"] == "sum":
            text = name
        else:
            text = _t(f"title.fn.{measure['fn']}", locale, field=_inside(name, locale))
        # What a person named stays as they wrote it.
        parts.append(_inside(text, locale) if parts and (name or measure["fn"] == "count") else text)
    value = parts[0]
    if len(parts) == 2:
        op = spec.get("combine")
        value = _t(f"title.combine.{op}" if op else "pair", locale, first=parts[0], second=parts[1])
    if spec.get("currency"):
        value += f" ({spec['currency']})"
    group = spec.get("group_by")
    if not group:
        return value
    if group.get("bucket"):
        return _t(f"title.each.{group['bucket']}", locale, value=value)
    key = f"title.group.{group['key']}"
    by = names.get(key) or result.get("group_label")
    if not by:
        by = _inside(field(group["key"]) or _t("field_gone", locale), locale)
    return _t("by", locale, value=value, group=by)
