# SPDX-License-Identifier: AGPL-3.0-only

"""Calculates a checked formula for one work item.

It walks the tree that `check` gave and nothing else: no Python is run from it and no database is read from it. What it
reads comes from an `Env`, which the caller fills: the item's values, its sub-items' values, today's date and the
working week. A part that cannot be calculated gives a `Blank` with a short code, which passes up to the result, so that
a broken formula shows no value and says why rather than showing a wrong number.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, tzinfo
from decimal import ROUND_HALF_UP, Context, Decimal, DivisionByZero, InvalidOperation, Overflow, localcontext

from projectzero.items import money
from projectzero.items.formula import kinds
from projectzero.items.formula.calendar import MAX_WORKING_DAYS, SUNDAY, SUNDAY_TO_THURSDAY, WeekCalendar
from projectzero.items.formula.functions import FUNCTIONS, add_months
from projectzero.items.formula.problems import FIELD, TEMPLATE
from projectzero.items.formula.values import (
    DIVIDE_BY_ZERO,
    FIRST_YEAR,
    LAST_YEAR,
    MISSING,
    NO_WORKING_DAYS,
    NOT_WHOLE,
    OUT_OF_RANGE,
    OUTSIDE_YEARS,
    STALE,
    Blank,
    Choice,
    Duration,
    as_text,
    coerce,
    fold,
    is_blank,
)

# The largest number a field holds: 20 digits, 6 of them after the point (`pz_items_value.value_number`).
MAX_NUMBER = Decimal(10) ** 14
NUMBER_PLACES = 6
# The longest text a formula gives or builds on the way.
MAX_TEXT = 10_000
_CONTEXT = Context(prec=34, Emax=999_999, Emin=-999_999, traps=[DivisionByZero, InvalidOperation, Overflow])


@dataclass
class Env:
    """What a formula reads when it is calculated for one item.

    `fields` maps a field ID to its value on the item (a dropdown's value as a `Choice`) and `builtins` a built-in key
    to its value (`priority` and `status_group` as their keys). `children` maps `(kind, id)` to the values on each
    sub-item. Missing keys read as empty.

    A template rule reads `start`, the day the template is applied, `variables` by key and `dates` by
    `("item", "3.due")` or `("cycle", "cycle1.end")`.
    """

    today: date
    tz: tzinfo = UTC
    locale: str = "en"
    calendar: WeekCalendar = field(default_factory=lambda: WeekCalendar(SUNDAY_TO_THURSDAY, frozenset(), SUNDAY))
    fields: dict = field(default_factory=dict)
    builtins: dict = field(default_factory=dict)
    children: dict = field(default_factory=dict)
    dialect: str = FIELD
    start: date | None = None
    variables: dict = field(default_factory=dict)
    dates: dict = field(default_factory=dict)

    def field(self, id):
        return self.fields.get(str(id))

    def builtin(self, key):
        return self.builtins.get(key)

    def children_of(self, kind, id):
        return self.children.get((kind, str(id)), ())


@dataclass(frozen=True)
class Result:
    """A value, or None with the reason: `error` is "" when the formula gives nothing on purpose, `empty` when
    something it reads is empty, and an error code otherwise."""

    value: object
    error: str = ""

    @property
    def ok(self):
        return self.value is not None


def evaluate(tree, type_, env):
    """The result of a checked tree. `type_` is the type `check` gave the whole formula."""
    with localcontext(_CONTEXT):
        value = _Interpreter(env).value(tree)
        if not is_blank(value):
            try:
                value = _finish(value, kinds.Type.parse(tree["t"]), type_, env)
            except (Overflow, OverflowError, InvalidOperation):
                # Rounding or converting a local date to UTC can cross the storage boundary.
                return Result(None, OUT_OF_RANGE)
    if is_blank(value):
        return Result(None, value.code or "")
    return Result(value)


def _finish(value, node_type, type_, env):
    """The value as it is stored: a number to six places, an amount to its currency's places, an option as its name."""
    if type_.kind in (kinds.NUMBER, kinds.MONEY):
        places = money.decimals(type_.currency) if type_.kind == kinds.MONEY else NUMBER_PLACES
        rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        return rounded if abs(rounded) < MAX_NUMBER else Blank(OUT_OF_RANGE)
    if env.dialect == TEMPLATE and isinstance(value, date) and not FIRST_YEAR <= value.year <= LAST_YEAR:
        # A rule that lands decades away is almost always a slip, such as `+ 80 years` for `+ 80 days`.
        return Blank(OUTSIDE_YEARS)
    if type_.kind == kinds.DATETIME and isinstance(value, datetime):
        return value.astimezone(UTC)
    if type_.kind == kinds.TEXT:
        text = as_text(value, node_type, env.tz)
        return text if len(text) <= MAX_TEXT else Blank(OUT_OF_RANGE)
    return value


class _Interpreter:
    """Also what the functions table calls back: `value`, `day`, `local`, `joined`, `children`."""

    def __init__(self, env):
        self.env = env
        self.calendar = env.calendar
        self._kinds = {
            "num": self._num,
            "text": self._text,
            "bool": self._bool,
            "field": self._field,
            "builtin": self._builtin,
            "neg": self._neg,
            "chain": self._chain,
            "cmp": self._cmp,
            "call": self._call,
            "date": self._date,
            "dur": self._duration,
            "today": self._today,
            "start": self._start,
            "var": self._variable,
            "item": self._template_date,
            "cycle": self._template_date,
        }

    def value(self, node):
        try:
            return self._kinds[node["k"]](node)
        except (DivisionByZero, ZeroDivisionError):
            return Blank(DIVIDE_BY_ZERO)
        except (Overflow, OverflowError):
            return Blank(OUT_OF_RANGE)
        except InvalidOperation:
            # 0 / 0, or rounding a number too large to keep every digit of.
            return Blank(OUT_OF_RANGE)

    # Helpers for the functions table

    def day(self, value):
        """The day of a date, or of a date with a time where the organization is."""
        return value.astimezone(self.env.tz).date() if isinstance(value, datetime) else value

    def local(self, value):
        return value.astimezone(self.env.tz) if isinstance(value, datetime) else value

    def joined(self, args):
        """Both `&` and CONCAT skip empty values and propagate errors."""
        parts = []
        remaining = MAX_TEXT
        for arg in args:
            value = self.value(arg)
            if is_blank(value):
                if value.is_error:
                    return value
                continue
            part = as_text(value, kinds.Type.parse(arg["t"]), self.env.tz)
            remaining -= len(part)
            if remaining < 0:
                return Blank(OUT_OF_RANGE)
            parts.append(part)
        return "".join(parts)

    def children(self, node):
        type_ = kinds.Type.parse(node["t"])
        return [self._read(raw, node["k"], node["id"], type_) for raw in self.env.children_of(node["k"], node["id"])]

    # The tree

    def _num(self, node):
        return Decimal(node["v"])

    def _text(self, node):
        return node["v"]

    def _bool(self, node):
        return node["v"]

    def _field(self, node):
        return self._read(self.env.field(node["id"]), "field", node["id"], kinds.Type.parse(node["t"]))

    def _builtin(self, node):
        return self._read(self.env.builtin(node["id"]), "builtin", node["id"], kinds.Type.parse(node["t"]))

    def _date(self, node):
        return date.fromisoformat(node["v"])

    def _duration(self, node):
        return Duration(int(node["n"]), node["unit"])

    def _today(self, node):
        return self.env.today

    def _start(self, node):
        return MISSING if self.env.start is None else self.env.start

    def _variable(self, node):
        return coerce(self.env.variables.get(node["key"]), kinds.Type.parse(node["t"]))

    def _template_date(self, node):
        key = f"{node['n']}.{node['part']}" if node["k"] == "item" else f"{node['key']}.{node['part']}"
        return coerce(self.env.dates.get((node["k"], key)), kinds.T_DATE)

    def _read(self, raw, kind, id, type_):
        if kind == "builtin" and type_.kind == kinds.OPTION and raw is not None:
            return _choice(id, raw, self.env.locale)
        return coerce(raw, type_)

    def _neg(self, node):
        value = self.value(node["arg"])
        return value if is_blank(value) else -value

    def _chain(self, node):
        if node["ops"][0] == "&":
            return self.joined(node["args"])
        values = [self.value(arg) for arg in node["args"]]
        blank = _first_blank(values)
        if blank is not None:
            return blank
        result = values[0]
        for op, value in zip(node["ops"], values[1:]):
            if isinstance(result, date):
                # Only a template rule moves a date with a sign; a formula field uses DATEADD.
                result = self._move(result, value, -1 if op == "-" else 1)
                if is_blank(result):
                    return result
            elif op == "+":
                result += value
            elif op == "-":
                result -= value
            elif op == "*":
                result *= value
            elif value == 0:
                return Blank(DIVIDE_BY_ZERO)
            else:
                result /= value
        return result

    def _move(self, day, by, sign):
        """`day` moved by a number of days or a length of time, forwards or backwards."""
        if not isinstance(by, Duration):
            if by != by.to_integral_value():
                return Blank(NOT_WHOLE)
            return day + timedelta(days=sign * int(by))
        count = sign * by.count
        if by.unit == "days":
            return day + timedelta(days=count)
        if by.unit == "weeks":
            return day + timedelta(days=7 * count)
        if by.unit == "months":
            return add_months(day, count)
        if by.unit == "years":
            return add_months(day, 12 * count)
        if abs(count) > MAX_WORKING_DAYS:
            return Blank(OUT_OF_RANGE)
        moved = self.calendar.add_working_days(day, count)
        return Blank(NO_WORKING_DAYS) if moved is None else moved

    def _cmp(self, node):
        left, right = (self.value(arg) for arg in node["args"])
        blank = _first_blank([left, right])
        if blank is not None:
            return blank
        left, right = self._comparable(left, right)
        if left is None:
            return Blank(STALE)
        op = node["op"]
        if op == "=":
            return left == right
        if op == "<>":
            return left != right
        if op == "<":
            return left < right
        if op == ">":
            return left > right
        if op == "<=":
            return left <= right
        return left >= right

    def _comparable(self, left, right):
        """Both sides as values that Python compares as a person would."""
        if isinstance(left, Choice) or isinstance(right, Choice):
            choice, other = (left, right) if isinstance(left, Choice) else (right, left)
            if isinstance(other, Choice):
                return choice.id, other.id
            return True, choice.matches(other)
        if isinstance(left, str) and isinstance(right, str):
            return fold(left), fold(right)
        if isinstance(left, date) and isinstance(right, date):
            if isinstance(left, datetime) and isinstance(right, datetime):
                return left, right
            return self.day(left), self.day(right)
        if isinstance(left, bool) and isinstance(right, bool):
            return left, right
        if isinstance(left, Decimal) and isinstance(right, Decimal):
            return left, right
        return None, None

    def _call(self, node):
        result = FUNCTIONS[node["fn"]].run(self, node)
        if isinstance(result, str) and len(result) > MAX_TEXT:
            return Blank(OUT_OF_RANGE)
        return result


def _first_blank(values):
    """An error among the values if there is one, otherwise the first empty value, otherwise None."""
    blanks = [value for value in values if is_blank(value)]
    if not blanks:
        return None
    return next((blank for blank in blanks if blank.is_error), blanks[0])


def _choice(group, key, locale):
    """A priority or status group by its key, named in the person's language and equal to its name in either."""
    from projectzero.core.i18n import LOCALES, catalogue

    if key not in kinds.BUILTINS[group].options:
        return Blank(STALE)
    names = tuple(catalogue(one, "formulas")[f"option.{group}.{key}"] for one in LOCALES)
    return Choice(key, catalogue(locale, "formulas")[f"option.{group}.{key}"], names)
