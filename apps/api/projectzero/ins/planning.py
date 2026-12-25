# SPDX-License-Identifier: AGPL-3.0-only

"""Timeline and workload. Both read only the reader's own filtered rows, so a person's row says what the reader may
know of their work, and a project without a task the reader can open is not there."""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db import OperationalError
from django.db.models import Count, F, Max, Min, Q, Sum
from django.db.models.functions import Greatest, Least

from projectzero.core import calendar as work_calendar
from projectzero.core import i18n
from projectzero.core.models import OrgSettings
from projectzero.ins import buckets, compile, source_availability, source_work_items
from projectzero.items import status_sets
from plane.db.models import Project, User

# Before today, so that what ended just now is still in sight.
WEEKS_BACK = 2
MOST_PEOPLE = 20
# A person's tasks are placed one by one. More of them than this need a filter first.
MOST_TASKS = 5_000
_DAY = timedelta(days=1)
_TASK = ("pk", "name", "sequence_id", "project_id", "project__identifier", "target_date", "_group")


def compute(kind, items, plan, options, window):
    """The part of a `Result` that these two kinds add."""
    zone, week_starts = buckets.settings_clock()
    today = plan.now.astimezone(zone).date()
    try:
        with compile._statement_timeout(compile.STATEMENT_TIMEOUT_MS):
            if kind == "timeline":
                return _timeline(items, plan, options, today, *_days(options, window, today, week_starts, WEEKS_BACK))
            back = options["weeks"] - 1 if options["source"] == "time_entries" else 0
            first, last = _days(options, window, today, week_starts, back)
            return _workload(items, plan, options, today, buckets.starts(first, last, "week", week_starts, most=12))
    except OperationalError as error:
        if compile._is_timeout(error):
            raise compile.CardProblem("too_slow") from None
        raise


def _days(options, window, today, week_starts, back):
    if window:
        return window.first, window.last
    first = today - _DAY * ((today.weekday() - week_starts) % 7) - _DAY * 7 * back
    return first, first + _DAY * (7 * options["weeks"] - 1)


def _late(today):
    return source_work_items._open_item() & Q(target_date__lt=today)


def _timeline(items, plan, options, today, first, last):
    # PostgreSQL leaves out what is empty here, so a task with one date begins and ends on it.
    begin, end = Least("start_date", "target_date"), Greatest("start_date", "target_date")
    by_project = options["show"] == "projects"
    if by_project:
        rows = (
            items.exclude(state__group="cancelled")
            .order_by()
            .values("project_id")
            .annotate(
                _begin=Min(begin),
                _end=Max(end),
                _all=Count("pk"),
                _done=Count("pk", filter=Q(state__group="completed")),
                _late=Count("pk", filter=_late(today)),
            )
        )
    else:
        rows = items.annotate(_begin=begin, _end=end, _group=status_sets.group_column())
    dated = rows.filter(_begin__isnull=False)
    found = list(
        dated.filter(_begin__lte=last, _end__gte=first)
        .order_by("_end", "_begin", "project_id" if by_project else "pk")
        .values(*(("project_id", "_all", "_done", "_late") if by_project else _TASK), "_begin", "_end")[
            : options["limit"] + 1
        ]
    )
    shown = found[: options["limit"]]
    names = dict(Project.objects.filter(pk__in={row["project_id"] for row in shown}).values_list("pk", "name"))
    bars = []
    for row in shown:
        bar = {"start": row["_begin"].isoformat(), "end": row["_end"].isoformat(), "project_id": row["project_id"]}
        if by_project:
            bar |= {"key": row["project_id"], "label": names[row["project_id"]]}
            bar |= {"total": row["_all"], "done": row["_done"], "late": row["_late"]}
        else:
            due, group = row["target_date"], row["_group"]
            bar |= {"key": row["pk"], "label": row["name"], "place": names[row["project_id"]], "state_group": group}
            bar |= {"ref": f"{row['project__identifier']}-{row['sequence_id']}", "sequence_id": row["sequence_id"]}
            bar |= {"total": 1, "done": int(group == "completed")}
            bar |= {"late": int(bool(due) and due < today and group not in status_sets.FINISHED)}
        bars.append(bar)
    return {
        "from": first.isoformat(),
        "to": last.isoformat(),
        "today": today.isoformat(),
        "bars": bars,
        "more": len(found) > len(shown),
        "undated": rows.filter(_begin__isnull=True).count(),
    }


def _workload(items, plan, options, today, weeks):
    settings = OrgSettings.get()
    ends = weeks[-1] + 6 * _DAY
    this_week = next((week for week in weeks if week <= today <= week + 6 * _DAY), None)
    hours = options["measures"][0]["fn"] == "sum"
    capacity = _capacity(settings, weeks, hours, options.get("per_day"))
    load, left_out = defaultdict(lambda: defaultdict(Decimal)), {"undated": 0, "unestimated": 0}
    if options["source"] == "time_entries":
        days = items.filter(entry_date__range=(weeks[0], ends)).order_by().values("user_id", "entry_date")
        for row in days.annotate(_minutes=Sum("minutes")):
            week = max(start for start in weeks if start <= row["entry_date"])
            load[row["user_id"]][week] += Decimal(row["_minutes"]) / 60
    else:
        open_items = items.filter(source_work_items._open_item())
        left_out["undated"] = open_items.filter(target_date__isnull=True).count()
        planned = Q(target_date__lte=ends) | Q(start_date__lte=ends, target_date__isnull=False)
        tasks = source_work_items.GROUPS["assignees__id"].annotate(open_items.filter(planned), "_person")
        tasks = tasks.annotate(_amount=plan.measures[0].expression if hours else F("pk"))
        rows = list(tasks.order_by().values_list("_person", "start_date", "target_date", "_amount")[: MOST_TASKS + 1])
        if len(rows) > MOST_TASKS:
            raise compile.CardProblem("too_slow")
        working = work_calendar.working_week()
        for person, start, due, amount in rows:
            if not hours:
                if week := _week_of(due, weeks, today, this_week):
                    load[person][week] += 1
            elif amount is None:
                left_out["unestimated"] += 1
            else:
                for week, share in _spread(start, due, weeks, today, this_week, working):
                    load[person][week] += Decimal(amount) * share
    return _people(load, weeks, capacity, left_out, plan, hours)


def _week_of(due, weeks, today, this_week):
    """The week a task is due. A late one is still to do, so it is in the current week."""
    if due < today:
        return this_week
    return next((week for week in weeks if week <= due <= week + 6 * _DAY), None)


def _spread(start, due, weeks, today, this_week, working):
    """The share of a task in each week, by the working days that are left between today, or its start, and its due
    date. All of it is in the current week when no such day is left."""
    if due < today:
        return [(this_week, Decimal(1))] if this_week else []
    begin = min(max(start or due, today), due)
    days = [day for number in range((due - begin).days + 1) if working.is_working_day(day := begin + _DAY * number)]
    if not days:
        week = _week_of(due, weeks, today, this_week)
        return [(week, Decimal(1))] if week else []
    counts = {week: sum(week <= day <= week + 6 * _DAY for day in days) for week in weeks}
    return [(week, Decimal(count) / len(days)) for week, count in counts.items() if count]


def _capacity(settings, weeks, hours, per_day):
    """What one person can do in each week: its working hours, or its working days times the tasks of a day."""
    working = work_calendar.working_week()
    zone = ZoneInfo(settings.timezone or "UTC")
    found = {}
    for week in weeks:
        if hours:
            start, end = (datetime.combine(day, time.min, zone).astimezone(UTC) for day in (week, week + 7 * _DAY))
            work = source_availability._work_intervals(settings, start, end)
            found[week] = source_availability._hours(sum((stop - begin for begin, stop in work), timedelta()))
        else:
            found[week] = Decimal(per_day * sum(working.is_working_day(week + _DAY * number) for number in range(7)))
    return found


def _people(load, weeks, capacity, left_out, plan, hours):
    names = dict(User.objects.filter(pk__in=[person for person in load if person]).values_list("pk", "display_name"))

    def fullest(person):
        # Whoever has too much to do comes first, and what nobody has comes last.
        return (
            person is None,
            -max(load[person][week] - capacity[week] for week in weeks),
            names.get(person, "").lower(),
        )

    ordered = sorted((person for person in load if any(load[person].values())), key=fullest)
    rows = [
        {
            "key": person,
            "label": names[person] if person else i18n.t("dashboards.nobody", plan.locale),
            "cells": [
                {
                    "week": week.isoformat(),
                    "value": _text(load[person][week]),
                    "limit": _text(capacity[week]) if person else None,
                    "over": bool(person) and round(load[person][week], 2) > capacity[week],
                }
                for week in weeks
            ],
        }
        for person in ordered[:MOST_PEOPLE]
    ]
    return {
        "weeks": [{"from": week.isoformat(), "to": (week + 6 * _DAY).isoformat()} for week in weeks],
        "people": rows,
        "more": len(ordered) > len(rows),
        "unit": "hours" if hours else "tasks",
        **left_out,
    }


def _text(value):
    return compile._format_decimal(value.quantize(Decimal("0.01")), is_money=False, currency=None)


def behind(kind, items, plan, options, key):
    """The rows behind one bar of a timeline, or behind one week of a person, `<person or None>|<first day>`."""
    if kind == "timeline":
        try:
            return items.filter(**{"project_id" if options["show"] == "projects" else "pk": UUID(str(key))})
        except ValueError:
            return items.none()
    person, _, week = str(key).partition("|")
    try:
        person, week = None if person == "None" else UUID(person), date.fromisoformat(week)
    except ValueError:
        return items.none()
    end = week + 6 * _DAY
    if options["source"] == "time_entries":
        return items.filter(user_id=person, entry_date__range=(week, end))
    today = plan.now.astimezone(buckets.settings_clock()[0]).date()
    if end < today:
        return items.none()
    due = Q(target_date__range=(max(week, today), end))
    if options["measures"][0]["fn"] == "sum":
        # The estimate of a task that lasts for weeks has a share in each of them.
        due |= Q(start_date__lte=end, target_date__gt=end)
    if week <= today:
        due |= Q(target_date__lt=today)
    open_items = items.filter(source_work_items._open_item())
    tasks = source_work_items.GROUPS["assignees__id"].annotate(open_items, "_person")
    return items.filter(pk__in=tasks.filter(due, _person=person).values("pk"))


def table(result, locale):
    """The same rows as a table, for a file."""

    def t(key, **values):
        return i18n.t(f"dashboards.{key}", locale, **values)

    if result["kind"] == "timeline":
        headers = [t("column.name"), t("column.start"), t("column.end"), t("column.done"), t("column.late")]
        rows = [
            [bar["label"], bar["start"], bar["end"], t("part", part=bar["done"], whole=bar["total"]), str(bar["late"])]
            for bar in result["bars"]
        ]
        return headers, rows
    headers = [t("column.person"), *(f"{week['from']} – {week['to']}" for week in result["weeks"])]
    return headers, [[row["label"], *(_cell_text(cell, t) for cell in row["cells"])] for row in result["people"]]


def _cell_text(cell, t):
    if cell["limit"] is None:
        return cell["value"]
    return t("over" if cell["over"] else "part", part=cell["value"], whole=cell["limit"])
