# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Steps that decide, repeat, wait or keep something. None of them changes anything."""

from datetime import datetime, time, timedelta

from django.utils import timezone

from projectzero.auto.flow import check, data, scope, steps, values
from projectzero.auto.flow.steps import Done, Each, End, Field, Wait
from projectzero.auto.registry import Bad
from projectzero.auto.events import project_items
from projectzero.core import calendar, zones
from projectzero.items import query

VALUES, TASK, REQUEST = "values", "task", "request"
ABOUT = (
    Field("about", "choice", required=True, default=VALUES, options=(VALUES, TASK, REQUEST)),
    Field("compare", "compare", required=True, templated=True, shown_if={"about": VALUES}),
    Field("item", "item", required=True, templated=True, default="{{ trigger.task.id }}", shown_if={"about": TASK}),
    Field(
        "request",
        "item",
        required=True,
        templated=True,
        default="{{ trigger.request.id }}",
        shown_if={"about": REQUEST},
    ),
    Field("conditions", "conditions", required=True, shown_if={"about": [TASK, REQUEST]}),
)


def _is_true(ctx, params):
    if params["about"] == VALUES:
        return holds(params["compare"])
    author = ctx.author.id
    if params["about"] == TASK:
        id = data.task_id(ctx.author, params["item"])
        rows = project_items().filter(id=id, project__in=scope.projects(author, ctx.place))
        rows, ignored = query.apply(rows, params["conditions"], author, ctx.place.get("project"))
        if ignored:
            raise Bad("condition_unavailable")
        return rows.exists()
    request = next(iter(data.requests(ctx.author, [scope.uuid_of(params["request"])])), None)
    if not request or scope.uuid_of(request["department"]) not in scope.departments(author, ctx.place):
        raise Bad("target_gone")
    return query.matches(request["id"], params["conditions"], author)


@steps.register("if", "logic", icon="split", fields=ABOUT, ports=("yes", "no"))
def branch(ctx, params):
    answer = _is_true(ctx, params)
    return Done({"result": answer}, "yes" if answer else "no")


@steps.register("only_if", "logic", icon="filter", fields=ABOUT)
def only_if(ctx, params):
    answer = _is_true(ctx, params)
    return Done({"result": answer}, steps.NEXT if answer else None)


@steps.register(
    "switch",
    "logic",
    icon="signpost",
    ports=("else",),
    ports_from="cases",
    fields=(
        Field("value", "text", required=True, templated=True, keep=True),
        Field("cases", "cases", required=True, templated=True),
    ),
)
def switch(ctx, params):
    found = next((case["key"] for case in params["cases"] if is_same(params["value"], case.get("is"))), "else")
    return Done({"value": params["value"], "case": found}, found)


@steps.register(
    "for_each",
    "logic",
    icon="repeat",
    ports=("each", "done"),
    fields=(Field("list", "text", required=True, templated=True, keep=True),),
    sample={"count": 2, "results": [{}, {}]},
)
def for_each(ctx, params):
    if params["list"] is None:
        return Each([])
    if not isinstance(params["list"], list):
        raise Bad("not_a_list")
    return Each(params["list"])


@steps.register(
    "wait",
    "logic",
    icon="clock",
    fields=(
        Field("mode", "choice", required=True, default="duration", options=("duration", "date", "time")),
        Field(
            "duration",
            "duration",
            required=True,
            templated=True,
            default={"amount": 1, "unit": "days"},
            shown_if={"mode": "duration"},
        ),
        Field("date", "date", required=True, templated=True, shown_if={"mode": "date"}),
        Field("time", "time", required=True, default="09:00", shown_if={"mode": ["date", "time"]}),
        Field("workdays_only", "switch", default=True, shown_if={"mode": "time"}),
    ),
    resume=lambda ctx, row: Done(row.output),
    sample={"until": "2030-01-06T09:00:00+00:00"},
)
def wait(ctx, params):
    until = _until(params, timezone.now())
    output = {"until": until.astimezone(zones.organization()).isoformat()}
    if ctx.preview:
        return Done({"_preview": True, **output})
    if until > ctx.latest:
        raise Bad("wait_too_long")
    return Wait(until, output)


def _until(params, now):
    if params["mode"] == "duration":
        amount, unit = params["duration"]["amount"], params["duration"]["unit"]
        return now + timedelta(seconds=float(amount) * check.UNITS[unit])
    zone, clock = zones.organization(), time.fromisoformat(params["time"])
    if params["mode"] == "date":
        when = values.moment(params["date"])
        when = when if isinstance(when, datetime) else datetime.combine(when, clock, zone)
        return max(when, now)
    # The next time the clock shows this, on a working day if one is wanted.
    week, day = calendar.working_week(), now.astimezone(zone).date()
    for _ in range(366):
        when = datetime.combine(day, clock, zone)
        if when > now and (not params.get("workdays_only") or week.is_working_day(day)):
            return when
        day += timedelta(days=1)
    raise Bad("wait_too_long")


@steps.register(
    "set_values",
    "logic",
    icon="braces",
    fields=(
        Field(
            "rows",
            "rows",
            required=True,
            templated=True,
            item_fields=(
                Field("name", "text", required=True, most=60),
                Field("value", "text", templated=True, keep=True),
            ),
        ),
    ),
)
def set_values(ctx, params):
    return {row["name"].strip(): row["value"] for row in params["rows"]}


@steps.register(
    "stop",
    "logic",
    icon="octagon-x",
    ports=(),
    fields=(
        Field("outcome", "choice", required=True, default="done", options=("done", "failed")),
        Field("message", "text", templated=True, most=500),
    ),
)
def stop(ctx, params):
    return End(params["outcome"] == "failed", params["message"])


# Comparing.


def holds(tree):
    """Whether `{"all" | "any": [{"left", "op", "right"}]}` is true."""
    [(word, rows)] = tree.items()
    answers = (_holds(row.get("left"), row["op"], row.get("right")) for row in rows)
    return all(answers) if word == "all" else any(answers)


def _holds(left, op, right):
    match op:
        case "is":
            return is_same(left, right)
        case "is_not":
            return not is_same(left, right)
        case "contains":
            return _contains(left, right)
        case "contains_not":
            return not _contains(left, right)
        case "starts":
            return _plain(left).startswith(_plain(right))
        case "more" | "less":
            pair = _pair(left, right)
            return pair is not None and (pair[0] > pair[1] if op == "more" else pair[0] < pair[1])
        case "in":
            options = right if isinstance(right, list) else values.as_text(right).split(",")
            return any(is_same(left, each) for each in options)
        case "empty":
            return _is_empty(left)
        case "not_empty":
            return not _is_empty(left)


def _is_empty(value):
    return value in (None, "", [], {}) or isinstance(value, str) and not value.strip()


def _plain(value):
    return values.as_text(value).strip().casefold()


def is_same(left, right):
    """A person or a status is the same as its ID and as its name. Numbers are the same however they are written."""
    if _is_empty(left) or _is_empty(right):
        return _is_empty(left) and _is_empty(right)
    if isinstance(left, dict) or isinstance(right, dict):
        return not _names(left).isdisjoint(_names(right)) or left == right
    pair = values.number(left), values.number(right)
    if None not in pair:
        return pair[0] == pair[1]
    return left == right or _plain(left) == _plain(right)


def _names(value):
    if isinstance(value, dict):
        return {_plain(value[key]) for key in ("id", "name", "code", "email") if value.get(key)}
    return {_plain(value)}


def _contains(left, right):
    if _is_empty(right):
        return True
    if isinstance(left, list):
        return any(is_same(each, right) for each in left)
    return _plain(right) in _plain(left)


def _pair(left, right):
    """Both as numbers, or both as times."""
    pair = values.number(left), values.number(right)
    if None not in pair:
        return pair
    pair = [values.moment(each) for each in (left, right)]
    if None in pair:
        return None
    zone = zones.organization()
    return [each if isinstance(each, datetime) else datetime.combine(each, time(), zone) for each in pair]
