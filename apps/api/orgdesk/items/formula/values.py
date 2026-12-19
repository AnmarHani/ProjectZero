# SPDX-License-Identifier: AGPL-3.0-only

"""The values a formula calculates with, and what it gives when it cannot calculate.

Numbers and amounts are `Decimal`, dates `date`, dates with a time an aware `datetime`, a tick `bool`, a text `str`
and an option a `Choice`. When a value is missing the result is a `Blank`, never zero (FR-19 edge cases). A blank
carries why: no code when the formula itself gives nothing (an `IF` without a second result), `empty` when something
it reads is empty, and a short error code otherwise. The code is stored beside the empty value (design 8.2).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from orgdesk.items.formula import kinds

EMPTY = "empty"
DIVIDE_BY_ZERO = "divide_by_zero"
OUT_OF_RANGE = "out_of_range"
BAD_ARGUMENT = "bad_argument"
# An input no longer gives what the formula was checked for, for example a field whose options changed type.
STALE = "stale"
NO_WORKING_DAYS = "no_working_days"
# A date of a template rule before 2000 or after 2100 (design 11.14).
OUTSIDE_YEARS = "outside_years"
# A number of days added to a date that is not whole.
NOT_WHOLE = "not_whole"
CODES = (EMPTY, DIVIDE_BY_ZERO, OUT_OF_RANGE, BAD_ARGUMENT, STALE, NO_WORKING_DAYS, OUTSIDE_YEARS, NOT_WHOLE)
FIRST_YEAR, LAST_YEAR = 2000, 2100


@dataclass(frozen=True)
class Blank:
    code: str | None = None

    @property
    def is_error(self):
        """Something went wrong, as opposed to nothing being there. An error passes through what ignores blanks."""
        return self.code not in (None, EMPTY)


NOTHING = Blank()
MISSING = Blank(EMPTY)


@dataclass(frozen=True)
class Choice:
    """An option of a dropdown, or a priority or status group. `words` are what it equals when compared with text."""

    id: str
    label: str
    words: tuple = ()

    def matches(self, text):
        wanted = fold(text)
        return any(fold(word) == wanted for word in (self.id, self.label, *self.words) if word)


@dataclass(frozen=True)
class Duration:
    """A length of time: `count` of `unit`, which is days, weeks, months, years or working_days."""

    count: int
    unit: str


def fold(text):
    """Texts are compared as a spreadsheet does: without regard to case or to spaces at either end."""
    return " ".join(text.split()).casefold()


def is_blank(value):
    return isinstance(value, Blank)


def coerce(value, type_):
    """An input as the interpreter needs it, a `Blank` when it is empty, or `Blank(STALE)` when it is of another kind.

    A checkbox is never empty: one nobody ticked is unticked. A text of spaces only is empty. A date with a time read
    as a date is its day.
    """
    kind = type_.kind
    if value is None or (isinstance(value, str) and not value.strip()):
        return False if kind == kinds.CHECKBOX else MISSING
    if kind in (kinds.NUMBER, kinds.MONEY):
        if isinstance(value, bool) or not isinstance(value, (Decimal, int, float, str)):
            return Blank(STALE)
        try:
            number = Decimal(str(value))
        except ArithmeticError:
            return Blank(STALE)
        return number if number.is_finite() else Blank(STALE)
    if kind == kinds.DATE:
        if isinstance(value, datetime):
            return value.date()
        return value if isinstance(value, date) else Blank(STALE)
    if kind == kinds.DATETIME:
        if isinstance(value, datetime):
            return value if value.tzinfo else value.replace(tzinfo=UTC)
        return Blank(STALE)
    if kind == kinds.CHECKBOX:
        return value if isinstance(value, bool) else Blank(STALE)
    if kind == kinds.TEXT:
        return value if isinstance(value, str) else Blank(STALE)
    if kind == kinds.OPTION:
        return value if isinstance(value, Choice) else Blank(STALE)
    return Blank(STALE)


def as_text(value, type_, tz):
    """How a value reads when it is joined into a text with `&` or `CONCAT`."""
    from orgdesk.items import money

    if value is True or value is False:
        return "TRUE" if value else "FALSE"
    if isinstance(value, Decimal):
        if type_.kind == kinds.MONEY:
            places = money.decimals(type_.currency)
            return f"{value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP):f} {type_.currency}"
        return _plain(value)
    if isinstance(value, datetime):
        return value.astimezone(tz).strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Choice):
        return value.label
    return value


def _plain(number):
    """`12.50` as `12.5` and `1E+3` as `1000`."""
    text = f"{number.normalize():f}"
    return "0" if text in ("-0", "0") else text
