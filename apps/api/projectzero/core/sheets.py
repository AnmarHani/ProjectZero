# SPDX-License-Identifier: AGPL-3.0-only

"""The table in a CSV or Excel file, for whatever reads one: it knows nothing of what the table is about.

    sheet = sheets.read(file)
    sheet.names         # the first row that holds anything, as text
    sheet.rows          # the rows below it that hold anything: Row(number, cells), as long as `names`
    sheet.problems      # cells that hold an error of Excel's: Problem(row, column, code)

A cell is a `str`, `int`, `float`, `bool`, `date`, `datetime` or None. A formula gives the result that was saved with
it and is never calculated, and a number shown as a percentage is the text that a person sees, such as "50%". Row
numbers are those that a spreadsheet shows.

A CSV file says nothing about its encoding or its separator, so both are guessed. `sheet.encoding` and
`sheet.separator` say how it was read, and whoever knows better gives them to `read`. A file that cannot be read, or
is larger than the limits, is an `Invalid` with a text for people.
"""

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import NamedTuple
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.styles.numbers import is_datetime

from projectzero.core.errors import Invalid

MOST_BYTES = 10 * 1024 * 1024
MOST_ROWS = 5000
MOST_COLUMNS = 100
# What an Excel file, which is a zip, may hold unpacked.
MOST_UNPACKED = 100 * 1024 * 1024
MOST_PARTS = 2000

ENCODINGS = {"utf-8": "utf-8-sig", "utf-16": "utf-16", "windows-1256": "cp1256", "windows-1252": "cp1252"}
SEPARATORS = (",", ";", "\t", "|")
CSV, XLSX = "csv", "xlsx"
# How the files begin of Excel before 2007, and of a workbook with a password.
OLD_EXCEL = b"\xd0\xcf\x11\xe0"
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
# As many rows as tell the separator.
LOOKED_AT = 50


class Row(NamedTuple):
    number: int
    cells: list


class Problem(NamedTuple):
    row: int
    column: int
    code: str


@dataclass
class Sheet:
    names: list
    rows: list
    problems: list = field(default_factory=list)
    kind: str = CSV
    # Of an Excel file: its visible sheets, and the one that was read.
    sheets: list = field(default_factory=list)
    sheet: str | None = None
    # Of a CSV file.
    encoding: str | None = None
    separator: str | None = None


def read(file, *, sheet=None, encoding=None, separator=None):
    """The table in `file`, which is open for reading bytes. An unknown `sheet`, `encoding` or `separator` counts for
    nothing."""
    data = file.read(MOST_BYTES + 1)
    if len(data) > MOST_BYTES:
        raise _refused("too_large", limit=MOST_BYTES // 1024 // 1024)
    if data.startswith(OLD_EXCEL):
        raise _refused("old_excel")
    if data.startswith(b"PK"):
        return _excel(data, sheet)
    return _csv(data, encoding, separator)


def _refused(code, **details):
    return Invalid(code, details, message_key=f"sheets.{code}")


def _table(records, **about):
    """The first record that holds anything names the columns, and the empty ones below it are left out."""
    names, rows, problems, width = None, [], [], 0
    for number, cells in records:
        for column, cell in enumerate(cells):
            if isinstance(cell, _Error):
                problems.append(Problem(number, column, "cell_error"))
                cells[column] = None
        while cells and cells[-1] is None:
            cells.pop()
        if not cells:
            continue
        width = max(width, len(cells))
        if width > MOST_COLUMNS:
            raise _refused("too_many_columns", limit=MOST_COLUMNS)
        if names is None:
            names = [" ".join(str(cell).split()) if cell is not None else "" for cell in cells]
            continue
        rows.append(Row(number, cells))
        if len(rows) > MOST_ROWS:
            raise _refused("too_many_rows", limit=MOST_ROWS)
    if names is None:
        raise _refused("empty")
    names += [""] * (width - len(names))
    for row in rows:
        row.cells.extend([None] * (width - len(row.cells)))
    return Sheet(names, rows, problems, **about)


# CSV


def _csv(data, encoding, separator):
    encoding = encoding if encoding in ENCODINGS else _encoding(data)
    text = _decoded(data, encoding)
    # A picture or a PDF is full of them. One that slipped into a table is dropped.
    if len(_CONTROL.findall(text)) * 100 > len(text):
        raise _refused("unreadable")
    text = _CONTROL.sub("", text)
    if separator not in SEPARATORS:
        separator = _separator(text)
    try:
        return _table(enumerate(_records(text, separator), start=1), encoding=encoding, separator=separator)
    except csv.Error:
        raise _refused("unreadable") from None


def _records(text, separator):
    for record in csv.reader(io.StringIO(text, newline=""), delimiter=separator, skipinitialspace=True):
        yield [cell.strip() or None for cell in record]


def _encoding(data):
    """By the mark at the start of the file, or else by what its bytes can be."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    start = data[:4000]
    # Text in UTF-16 has an empty byte beside each Latin letter, and no other text has any.
    if start.count(0) > len(start) // 10:
        return "utf-16"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "windows-1256" if _looks_arabic(data) else "windows-1252"
    return "utf-8"


def _looks_arabic(data):
    """In Arabic most letters above 127 have another one beside them. In French or German they stand alone."""
    high = [byte > 127 for byte in data]
    beside = sum(one and (before or after) for before, one, after in zip([False, *high], high, [*high[1:], False]))
    return beside * 2 > sum(high)


def _decoded(data, encoding):
    codec = ENCODINGS[encoding]
    if encoding == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        # Without a mark, the empty bytes tell which half of a letter comes first.
        codec = "utf-16-be" if data[0:4000:2].count(0) > data[1:4000:2].count(0) else "utf-16-le"
    return data.decode(codec, errors="replace")


def _separator(text):
    """The one that gives most rows the same number of columns, and more than one."""

    def agreement(separator):
        widths = []
        try:
            for record in _records(text, separator):
                if any(record):
                    widths.append(len(record))
                if len(widths) == LOOKED_AT:
                    break
        except csv.Error:
            return 0, 0
        if not widths:
            # Nothing but this separator, so the file is empty.
            return 1, 0
        width, count = Counter(widths).most_common(1)[0]
        return (count / len(widths) if width > 1 else 0), width

    return max(SEPARATORS, key=agreement)


# Excel


class _Error:
    """In the place of a cell that holds an error, such as #REF!."""


def _excel(data, wanted):
    file = io.BytesIO(data)
    try:
        with ZipFile(file) as package:
            parts = package.infolist()
            # A part is never unpacked beyond the size that is written here, so this is the whole of it.
            if len(parts) > MOST_PARTS or sum(part.file_size for part in parts) > MOST_UNPACKED:
                raise _refused("too_large_unpacked")
            if "[Content_Types].xml" not in package.namelist():
                raise _refused("unreadable")
        book = load_workbook(file, read_only=True, data_only=True, keep_links=False)
        try:
            pages = {page.title: page for page in book.worksheets if page.sheet_state == "visible"}
            if not pages:
                raise _refused("empty")
            page = pages.get(wanted) or next(iter(pages.values()))
            # Some programs write a size that is wrong, and what lies outside of it would be missing.
            page.reset_dimensions()
            records = (
                (number, [_cell(cell) for cell in cells])
                for number, cells in enumerate(page.iter_rows(max_col=MOST_COLUMNS + 1), start=1)
            )
            return _table(records, kind=XLSX, sheets=list(pages), sheet=page.title)
        finally:
            book.close()
    except Invalid:
        raise
    except Exception as broken:
        # A damaged file fails in as many ways as there are parts in it.
        raise _refused("unreadable") from broken


def _cell(cell):
    value = cell.value
    if value is None:
        return None
    if cell.data_type == "e":
        return _Error()
    if isinstance(value, str):
        return _CONTROL.sub("", value).strip() or None
    if isinstance(value, datetime):
        return value if is_datetime(cell.number_format) == "datetime" else value.date()
    if isinstance(value, bool | date):
        return value
    if isinstance(value, time | timedelta):
        return str(value)
    # Excel shows 15 digits. The others are only how the number is kept.
    number = float(f"{value:.15g}")
    if "%" in (cell.number_format or ""):
        return f"{number * 100:.10g}%"
    return int(number) if number.is_integer() else number
