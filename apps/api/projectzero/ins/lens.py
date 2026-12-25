# SPDX-License-Identifier: AGPL-3.0-only

"""What a reader chose in the bar above a dashboard: a period, projects, people, and a comparison.

The choice only narrows the reader's own rows. Projects and people become conditions for the filter of the source, which
reads `Scoped` rows, and a period keeps the rows of some days. So a project or a person that the reader may not know
gives the same answer as one that does not exist.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from uuid import UUID

from projectzero.core.errors import Invalid
from projectzero.ins import buckets, spec
from projectzero.items.query import dynamic, tree

# Each named period and the relative day it is worked out from.
WORDS = {"this_week": "this:w", "this_month": "this:m", "this_quarter": "this:q", "last_30_days": "past:29:d"}
FIRST_YEAR, LAST_YEAR = 1970, 2200
MOST_CHOSEN = 50
# The periods that the small line of a number shows, with the current one.
LINE = 8

PROJECT_KEYS = dict.fromkeys(("work_items", "time_entries", "project_budgets", *spec.HISTORY_SOURCES), "project_id__in")
PERSON_KEYS = {
    **dict.fromkeys(("work_items", "requests", *spec.HISTORY_SOURCES), "assignee_id__in"),
    "time_entries": "user_id__in",
    "availability": "calendar_id__in",
    "meetings": "calendar_id__in",
}
# The date that a widget is about when neither it nor its measure names one.
SOURCE_DATES = {
    "work_items": "created_at",
    "requests": "submitted_at",
    "time_entries": "entry_date",
    "meetings": "starts_at",
    "approval_steps": "waiting_since",
    "service_targets": "target_start",
    "request_ratings": "resolved_at",
    "form_answers": "answered_on",
    "cycle_history": "snapshot_day",
    "status_history": "entered_at",
}
MEASURE_DATES = {
    "completed_items": "completed_at",
    "time_to_complete_hours": "completed_at",
    "time_to_resolve_hours": "resolved_at",
    "time_to_open_hours": "opened_at",
}
# A widget about how things are now has no past to look at.
NOW_MEASURES = {"age_days", "overdue_items", "approval_wait_hours", "late_steps", "step_late"}
NOW_FILTERS = {"state_group", "state_id", "status", "approval_state", "approval_target_state", "target_state"}


@dataclass(frozen=True)
class Choice:
    period: str = ""
    compare: bool = False
    projects: tuple = ()
    people: tuple = ()


NOTHING = Choice()


@dataclass(frozen=True)
class Window:
    """The days a widget counts, the date they are read from, and the earlier days they are compared with."""

    key: str
    first: date
    last: date
    before: tuple | None = None
    line: tuple = ()


@dataclass(frozen=True)
class Narrowed:
    trees: list
    window: Window | None = None
    # What was chosen and cannot be followed: "period", "project", "person".
    skipped: list = field(default_factory=list)


def read(params):
    """From the address: `period`, `compare`, `project` and `person`. Refuses what it cannot read."""
    period = params.get("period") or ""
    if period and period not in WORDS:
        _own_days(period)
    compare = params.get("compare") or ""
    if compare not in ("", "0", "1"):
        raise _bad("compare")
    return Choice(
        period=period,
        compare=compare == "1" and bool(period),
        projects=_ids(params.get("project"), "project"),
        people=_ids(params.get("person"), "person", tokens=dynamic.TOKENS),
    )


def narrow(kind, checked, viewer_id, trees, choice, now):
    """`trees` with the chosen projects and people, and the days to count."""
    source, skipped, trees = checked["source"], [], list(trees)
    if choice.projects:
        if key := PROJECT_KEYS.get(source):
            trees.append({key: ",".join(map(str, choice.projects))})
        else:
            skipped.append("project")
    if choice.people:
        if key := PERSON_KEYS.get(source):
            people = dynamic.people(choice.people, viewer_id)
            # Nobody is a choice too: an empty list would be read as no filter.
            trees.append({key: ",".join(map(str, people or [UUID(int=0)]))})
        else:
            skipped.append("person")
    window, own = None, checked.get("compare")
    today = now.astimezone(buckets.settings_clock()[0]).date() if choice.period or own else None
    if choice.period:
        if key := follows(kind, checked):
            first, last = days(choice.period)
            window = Window(key, first, last, *_earlier(choice, first, last, today, key, kind, own, source))
            trees[0:1] = _without(trees[0:1], key, checked)
        else:
            skipped.append("period")
    if window is None and own:
        first, last = today - timedelta(days=own["days"] - 1), today
        window = Window(own["date_key"], first, last, _step("", first, last), _line(source, "", first, last))
    return Narrowed(trees, window, skipped)


def follows(kind, checked):
    """The date by which a widget follows a period, or None when it says how things are now."""
    if kind == "calendar":
        return None
    if kind in ("timeline", "workload"):
        return "days"
    if "period" in checked:
        return checked["period"] or None
    dates = spec.DATES[checked["source"]]
    if compare := checked.get("compare"):
        return compare["date_key"]
    if (group := checked.get("group_by")) and group.get("bucket"):
        return group["key"] if group["key"] in dates else None
    asked = {key.partition("__")[0] for _, _, key, _ in tree.conditions(checked["filters"])}
    measured = [measure["key"] for measure in checked.get("measures", ()) if measure.get("key")]
    if asked & (NOW_FILTERS | dates) or NOW_MEASURES.intersection(measured):
        return None
    return next((MEASURE_DATES[key] for key in measured if key in MEASURE_DATES), SOURCE_DATES.get(checked["source"]))


def days(period):
    return dynamic.days(WORDS[period]) if period in WORDS else _own_days(period)


def _earlier(choice, first, last, today, key, kind, own, source):
    """The days before, and those of the small line. Too few people rate a request to compare two periods of it."""
    if kind not in ("number", "line") or source == "request_ratings":
        return None, ()
    line = _line(source, choice.period, first, last) if kind == "number" else ()
    if not (choice.compare or own):
        return None, line
    start, end = _step(choice.period, first, last)
    if first <= today < last and key not in spec.PLANNED:
        # Three days of this week are compared with the first three of the last one.
        end = min(end, start + (today - first))
    return (start, end), line


def _step(period, first, last):
    """The same period one earlier."""
    if months := {"this_month": 1, "this_quarter": 3}.get(period):
        return dynamic.months_from(first, -months), first - timedelta(days=1)
    return first - (last - first) - timedelta(days=1), first - timedelta(days=1)


def _line(source, period, first, last):
    if source in spec.HISTORY_SOURCES:
        # The recording may be younger than the line.
        return ()
    found = [(first, last)]
    while len(found) < LINE:
        found.append(_step(period, *found[-1]))
    return tuple(reversed(found))


def _without(own, key, checked):
    """The widget's own filters without the days it shows until a period is chosen."""
    if not own or own[0] is not checked["filters"]:
        return own
    kept = _pruned(own[0], key)
    return [kept] if kept else []


def _pruned(node, key):
    if (op := tree.operator(node)) and op.lower() == "and":
        children = [found for child in node[op] if (found := _pruned(child, key))]
        return {op: children} if children else {}
    if op:
        return node
    return {name: value for name, value in node.items() if name.partition("__")[0] != key}


def _own_days(period):
    parts = period.split("..") if isinstance(period, str) else ()
    try:
        first, last = (date.fromisoformat(part) for part in parts)
    except ValueError:
        raise _bad("period") from None
    if not (FIRST_YEAR <= first.year and first <= last and last.year <= LAST_YEAR) or last - first > timedelta(3660):
        raise _bad("period")
    return first, last


def _ids(raw, name, tokens=frozenset()):
    parts = [part for part in (raw or "").split(",") if part]
    if len(parts) > MOST_CHOSEN:
        raise _bad(name)
    try:
        return tuple(part if part in tokens else UUID(part) for part in parts)
    except ValueError:
        raise _bad(name) from None


def _bad(name):
    return Invalid("invalid", {"fields": {name: "invalid"}})
