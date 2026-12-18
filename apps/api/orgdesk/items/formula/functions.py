# SPDX-License-Identifier: AGPL-3.0-only

"""The fixed table of functions a formula may call (FR-19.2, FR-19.7).

Each function says how many values it takes, what it gives for the types of those values (`check`), and how it
calculates (`run`). `check` reports a problem through the checker and returns None; `run` gets the interpreter and
asks it for the value of each part only when it needs it, so that `IF` does not calculate the side it does not take.
"""

import calendar as months
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, Decimal
from typing import Callable

from orgdesk.items.formula import kinds
from orgdesk.items.formula.calendar import MAX_WORKING_DAYS
from orgdesk.items.formula.problems import DIALECTS, FIELD
from orgdesk.items.formula.values import (
    BAD_ARGUMENT,
    MISSING,
    NO_WORKING_DAYS,
    NOTHING,
    OUT_OF_RANGE,
    Blank,
    fold,
    is_blank,
)

MANY = None
# The most places `ROUND` keeps or rounds away, and the most days, weeks, months or years `DATEADD` moves.
MAX_DIGITS = 10
MAX_STEPS = 100_000

UNITS = {
    **dict.fromkeys(("days", "day", "يوم", "أيام", "ايام"), "days"),
    **dict.fromkeys(("weeks", "week", "أسبوع", "اسبوع", "أسابيع", "اسابيع"), "weeks"),
    **dict.fromkeys(("months", "month", "شهر", "أشهر", "اشهر", "شهور"), "months"),
    **dict.fromkeys(("years", "year", "سنة", "سنه", "سنوات", "عام", "أعوام"), "years"),
}
DIRECTIONS = {
    **dict.fromkeys(("next", "التالي", "بعد"), True),
    **dict.fromkeys(("previous", "السابق", "قبل"), False),
}


@dataclass(frozen=True)
class Function:
    least: int
    most: int | None
    check: Callable
    run: Callable
    dialects: tuple = DIALECTS
    # Its one value is a field read on each sub-item, not on the item itself.
    reads_children: bool = False

    def arity_problem(self, count):
        """The code of the problem when it is called with `count` values, or None."""
        if count >= self.least and (self.most is MANY or count <= self.most):
            return None
        return _ARITY.get((self.least, self.most), "takes_some")


_ARITY = {
    (0, 0): "takes_none",
    (1, 1): "takes_one",
    (2, 2): "takes_two",
    (3, 3): "takes_three",
    (1, 2): "takes_one_or_two",
    (2, 3): "takes_two_or_three",
    (1, MANY): "takes_some",
}


# Checking


def _same_as_first(c, node, types):
    if not c.need_amount(node["args"][0], types[0]):
        return None
    if len(types) > 1 and not c.need(node["args"][1], types[1], kinds.NUMBER, "needs_number"):
        return None
    return types[0]


def _extreme(c, node, types):
    if any(t is None for t in types):
        return None
    if all(t.is_amount for t in types):
        return c.join_amounts(node, types)
    for kind in (kinds.DATE, kinds.DATETIME):
        if all(t.kind == kind for t in types):
            return types[0]
    return c.problem("extreme_mixed", node, name=node["fn"])


def _if(c, node, types):
    condition, *results = types
    if not c.need(node["args"][0], condition, kinds.CHECKBOX, "needs_checkbox"):
        return None
    if any(t is None for t in results):
        return None
    if len(results) == 1 or results[0] == results[1]:
        return results[0]
    if all(t.is_amount for t in results):
        return c.join_amounts(node, results)
    return c.problem("results_differ", node)


def _logic(c, node, types):
    ok = [c.need(arg, t, kinds.CHECKBOX, "needs_checkbox") for arg, t in zip(node["args"], types)]
    return kinds.T_CHECKBOX if all(ok) else None


def _checkbox(c, node, types):
    return kinds.T_CHECKBOX


def _today(c, node, types):
    return kinds.T_DATE


def _days_apart(c, node, types):
    ok = [c.need_day(arg, t) for arg, t in zip(node["args"], types)]
    return kinds.T_NUMBER if all(ok) else None


def _dateadd(c, node, types):
    day, steps, unit = node["args"]
    ok = c.need_day(day, types[0]) & bool(c.need(steps, types[1], kinds.NUMBER, "needs_number"))
    if c.literal(unit, UNITS, "unknown_unit") is None or not ok:
        return None
    return types[0]


def _concat(c, node, types):
    return kinds.T_TEXT if all(t is not None for t in types) else None


def _sum_children(c, node, types):
    (arg,) = node["args"]
    if arg["k"] == "ref":
        # A name that did not resolve has been reported already.
        return None
    if arg["k"] not in ("field", "builtin"):
        return c.problem("children_needs_reference", arg)
    if types[0] is None:
        return None
    return types[0] if c.need_amount(arg, types[0], "children_needs_amount") else None


def _workday(c, node, types):
    ok = c.need_day(node["args"][0], types[0]) & bool(c.need(node["args"][1], types[1], kinds.NUMBER, "needs_number"))
    return kinds.T_DATE if ok else None


def _on_workday(c, node, types):
    ok = c.need_day(node["args"][0], types[0])
    if c.literal(node["args"][1], DIRECTIONS, "unknown_direction") is None or not ok:
        return None
    return kinds.T_DATE


def _of_day(c, node, types):
    return kinds.T_DATE if c.need_day(node["args"][0], types[0]) else None


# Running


def _round(mode):
    def run(r, node):
        value = r.value(node["args"][0])
        if is_blank(value):
            return value
        places = 0
        if len(node["args"]) > 1:
            places = r.value(node["args"][1])
            if is_blank(places):
                return places
            if places != places.to_integral_value() or abs(places) > MAX_DIGITS:
                return Blank(BAD_ARGUMENT)
        return value.quantize(Decimal(1).scaleb(-int(places)), rounding=mode)

    return run


def _abs(r, node):
    value = r.value(node["args"][0])
    return value if is_blank(value) else abs(value)


def _pick(choose):
    def run(r, node):
        found = []
        for arg in node["args"]:
            value = r.value(arg)
            if is_blank(value):
                if value.is_error:
                    return value
                continue
            found.append(value)
        return choose(found) if found else MISSING

    return run


def _run_if(r, node):
    condition = r.value(node["args"][0])
    if is_blank(condition):
        return condition
    if condition:
        return r.value(node["args"][1])
    return r.value(node["args"][2]) if len(node["args"]) > 2 else NOTHING


def _all_or_any(combine):
    def run(r, node):
        found = [r.value(arg) for arg in node["args"]]
        for value in found:
            if is_blank(value):
                return value if value.is_error else MISSING
        return combine(found)

    return run


def _not(r, node):
    value = r.value(node["args"][0])
    return value if is_blank(value) else not value


def _isblank(r, node):
    value = r.value(node["args"][0])
    if is_blank(value) and value.is_error:
        return value
    return is_blank(value)


def _run_today(r, node):
    return r.env.today


def _two_days(r, node):
    first, second = (r.value(arg) for arg in node["args"])
    for value in (first, second):
        if is_blank(value):
            return value
    return r.day(first), r.day(second)


def _days(r, node):
    both = _two_days(r, node)
    if is_blank(both):
        return both
    later, earlier = both
    return Decimal((later - earlier).days)


def _workdays(r, node):
    both = _two_days(r, node)
    if is_blank(both):
        return both
    start, end = both
    if abs((end - start).days) > MAX_WORKING_DAYS:
        return Blank(OUT_OF_RANGE)
    return Decimal(r.calendar.working_days_between(start, end))


def _steps(r, arg):
    """A count of days, weeks, months or years: a whole number that is not absurdly large."""
    steps = r.value(arg)
    if is_blank(steps):
        return steps
    if steps != steps.to_integral_value():
        return Blank(BAD_ARGUMENT)
    if abs(steps) > MAX_STEPS:
        return Blank(OUT_OF_RANGE)
    return int(steps)


def _run_dateadd(r, node):
    day_arg, steps_arg, unit_arg = node["args"]
    day = r.value(day_arg)
    if is_blank(day):
        return day
    steps = _steps(r, steps_arg)
    if is_blank(steps):
        return steps
    unit = UNITS[fold(unit_arg["v"])]
    local = r.local(day)
    if unit in ("days", "weeks"):
        moved = local + timedelta(days=steps * (7 if unit == "weeks" else 1))
    else:
        moved = _add_months(local, steps * (12 if unit == "years" else 1))
    return moved


def _add_months(day, count):
    """The same day `count` months later, or the month's last day when it is shorter: 31 January + 1 month is 28 or
    29 February."""
    number = day.year * 12 + day.month - 1 + count
    year, month = divmod(number, 12)
    month += 1
    if not 1 <= year <= 9999:
        raise OverflowError
    return day.replace(year=year, month=month, day=min(day.day, months.monthrange(year, month)[1]))


def _run_concat(r, node):
    parts = []
    for arg in node["args"]:
        value = r.value(arg)
        if is_blank(value):
            if value.is_error:
                return value
            continue
        parts.append(r.text(value, arg))
    return r.joined(parts)


def _run_sum_children(r, node):
    (arg,) = node["args"]
    total = None
    for value in r.children(arg):
        if is_blank(value):
            if value.is_error:
                return value
            continue
        total = value if total is None else total + value
    return MISSING if total is None else total


def _run_workday(r, node):
    day = r.value(node["args"][0])
    if is_blank(day):
        return day
    steps = _steps(r, node["args"][1])
    if is_blank(steps):
        return steps
    if abs(steps) > MAX_WORKING_DAYS:
        return Blank(OUT_OF_RANGE)
    found = r.calendar.add_working_days(r.day(day), steps)
    return Blank(NO_WORKING_DAYS) if found is None else found


def _run_on_workday(r, node):
    day = r.value(node["args"][0])
    if is_blank(day):
        return day
    found = r.calendar.on_working_day(r.day(day), DIRECTIONS[fold(node["args"][1]["v"])])
    return Blank(NO_WORKING_DAYS) if found is None else found


def _month_start(r, node):
    day = r.value(node["args"][0])
    return day if is_blank(day) else r.day(day).replace(day=1)


def _month_end(r, node):
    day = r.value(node["args"][0])
    if is_blank(day):
        return day
    day = r.day(day)
    return date(day.year, day.month, months.monthrange(day.year, day.month)[1])


def _week_start(r, node):
    day = r.value(node["args"][0])
    return day if is_blank(day) else r.calendar.week_start(r.day(day))


FUNCTIONS = {
    "ROUND": Function(1, 2, _same_as_first, _round(ROUND_HALF_UP)),
    "ROUNDUP": Function(1, 2, _same_as_first, _round(ROUND_UP)),
    "ROUNDDOWN": Function(1, 2, _same_as_first, _round(ROUND_DOWN)),
    "ABS": Function(1, 1, _same_as_first, _abs),
    "MIN": Function(1, MANY, _extreme, _pick(min)),
    "MAX": Function(1, MANY, _extreme, _pick(max)),
    "IF": Function(2, 3, _if, _run_if),
    "AND": Function(1, MANY, _logic, _all_or_any(all)),
    "OR": Function(1, MANY, _logic, _all_or_any(any)),
    "NOT": Function(1, 1, _logic, _not),
    "ISBLANK": Function(1, 1, _checkbox, _isblank),
    "TODAY": Function(0, 0, _today, _run_today),
    "DAYS": Function(2, 2, _days_apart, _days),
    "WORKDAYS": Function(2, 2, _days_apart, _workdays),
    "DATEADD": Function(3, 3, _dateadd, _run_dateadd),
    "CONCAT": Function(1, MANY, _concat, _run_concat),
    # A template rule has no sub-items and no built-in inputs (design 11.14).
    "SUMCHILDREN": Function(1, 1, _sum_children, _run_sum_children, dialects=(FIELD,), reads_children=True),
    "WORKDAY": Function(2, 2, _workday, _run_workday),
    "ONWORKDAY": Function(2, 2, _on_workday, _run_on_workday),
    "MONTHSTART": Function(1, 1, _of_day, _month_start),
    "MONTHEND": Function(1, 1, _of_day, _month_end),
    "WEEKSTART": Function(1, 1, _of_day, _week_start),
}
