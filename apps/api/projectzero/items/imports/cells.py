# SPDX-License-Identifier: AGPL-3.0-only

"""One cell of a file as what a field takes. A cell of an Excel file has its kind already, and that of a CSV file is
text."""

import re
from datetime import date, datetime

from projectzero.core import i18n, zones
from projectzero.proj.tpl import answers

DAY_FIRST, MONTH_FIRST = "dmy", "mdy"
ORDERS = (DAY_FIRST, MONTH_FIRST)
_DAY = re.compile(r"(\d{1,4})([/.\-])(\d{1,2})\2(\d{1,4})(?:[ T]+(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?)?")
_NAMED = re.compile(r"(?:(\d{1,2})[ \-]([^\W\d]+)\.?|([^\W\d]+)\.? (\d{1,2}))[ ,\-]+(\d{4})")
_BETWEEN = re.compile(r"[,;،؛\n]")
_NUMBER = re.compile(r"[-+]?[\d.,]*\d")


class Wrong(ValueError):
    """The cell is not what the field takes. The text for people is `imports.problem.<code>`."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def text(cell):
    """As a person sees it."""
    if cell is None:
        return ""
    if isinstance(cell, bool):
        return "yes" if cell else "no"
    if isinstance(cell, datetime):
        return cell.isoformat(sep=" ", timespec="minutes")
    return str(cell)


def several(cell):
    """The parts of a cell with several names, such as "Design, Legal"."""
    return [part for each in _BETWEEN.split(text(cell)) if (part := each.strip())]


def _digits(cell):
    return " ".join(answers.western(text(cell)).split())


def order_of(cells):
    """How the dates of a column are written: "dmy" or "mdy" when one of them shows it, None when it makes no
    difference, or "ask" when nobody can tell."""
    seen, same = set(), True
    for cell in cells:
        if not isinstance(cell, str) or not (found := _DAY.fullmatch(_digits(cell))):
            continue
        first, mark, second = found[1], found[2], found[3]
        # The year comes first, or the day does because of the dots.
        if len(first) > 2 or mark == ".":
            continue
        if int(first) > 12:
            seen.add(DAY_FIRST)
        elif int(second) > 12:
            seen.add(MONTH_FIRST)
        elif int(first) != int(second):
            same = False
    if len(seen) == 1:
        return seen.pop()
    return None if same and not seen else "ask"


def moment(cell, order):
    """A `date`, or a `datetime` where the cell has a time."""
    if isinstance(cell, date):
        return cell
    written = _digits(cell)
    try:
        if found := _DAY.fullmatch(written):
            one, mark, two, three, hour, minute = found.groups()
            if len(one) == 4:
                year, month, day = one, two, three
            elif order == MONTH_FIRST and mark != ".":
                month, day, year = one, two, three
            else:
                day, month, year = one, two, three
            year = int(year) + (2000 if len(year) == 2 else 0)
            if hour is None:
                return date(year, int(month), int(day))
            return datetime(year, int(month), int(day), int(hour), int(minute))
        if found := _NAMED.fullmatch(written):
            if month := answers.month(found[2] or found[3]):
                return date(int(found[5]), month, int(found[1] or found[4]))
        # With a time zone, as programs write it.
        return datetime.fromisoformat(written)
    except ValueError:
        raise Wrong("not_a_date") from None


def day(cell, order, zone=None):
    """The date that a moment with a time zone has in `zone`, or where the organization is."""
    found = moment(cell, order)
    if not isinstance(found, datetime):
        return found
    if found.tzinfo:
        try:
            found = found.astimezone(zone or zones.organization())
        except OverflowError:
            raise Wrong("not_a_date") from None
    return found.date()


def number(cell):
    """As text that a number field takes. The last of `.` and `,` is the decimal mark, unless it stands where thousands
    do."""
    if isinstance(cell, int | float) and not isinstance(cell, bool):
        return cell
    written = _digits(cell).replace(" ", "")
    percent = written.endswith("%")
    written = written.removesuffix("%")
    if not _NUMBER.fullmatch(written):
        raise Wrong("not_a_number")
    mark = max(".,", key=written.rfind)
    if written.count(mark) > 1 or (mark == "," and re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+", written)):
        mark = ""
    whole = "".join(char for char in written.lstrip("+") if char not in ".," or char == mark).replace(",", ".")
    return f"{float(whole) / 100:.10g}" if percent else whole


def percentage(cell):
    """50, "50" and "50%" are the same progress."""
    return number(cell.strip().removesuffix("%") if isinstance(cell, str) else cell)


def yes_or_no(cell):
    if isinstance(cell, bool):
        return cell
    written = _digits(cell).casefold()
    if written in YES:
        return True
    if written in NO:
        return False
    raise Wrong("not_yes_or_no")


YES = answers.YES | {"x", "y", "✓", "✔"} | {i18n.t("exports.yes", locale).casefold() for locale in i18n.LOCALES}
NO = answers.NO | {"n", "-"} | {i18n.t("exports.no", locale).casefold() for locale in i18n.LOCALES}
