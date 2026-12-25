# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Steps that write and read rows in Google Sheets and Excel, and that add events to calendars of Google and Outlook.

What a flow writes into a sheet is a value, never a formula: it can come from somebody outside."""

import base64
import re
from datetime import UTC, datetime, time, timedelta
from urllib.parse import quote, urlencode

from projectzero.auto.flow import connections, logic, outside, people, steps, values
from projectzero.auto.flow.oauth import GOOGLE, MICROSOFT
from projectzero.auto.flow.steps import OUTSIDE, Failed, Field
from projectzero.auto.registry import Bad
from projectzero.core import zones

SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
CALENDARS = "https://www.googleapis.com/calendar/v3/calendars"
GRAPH = "https://graph.microsoft.com/v1.0"
MOST_ROWS = 1000
_FORMULA = ("=", "+", "-", "@")

CELLS = Field(
    "cells",
    "rows",
    required=True,
    templated=True,
    item_fields=(
        Field("column", "text", required=True, most=200),
        Field("value", "text", templated=True, keep=True),
    ),
)
SHEET = Field("sheet", "text", required=True, templated=True, most=100)
TABLE = Field("table", "text", required=True, templated=True, most=255)
LIMIT = Field("limit", "number", required=True, default=100, least=1, most=MOST_ROWS)
ROWS = {"rows": [{"Name": "Sara", "Amount": 12}], "count": 1}


def _step(kind, source, icon, fields, sample):
    given = (
        Field("connection", "connection", required=True, source=source),
        *([] if kind.endswith("event") else [Field("file", "file", required=True, templated=True, source=source)]),
    )
    return steps.register(
        kind,
        "apps",
        icon=icon,
        effect=OUTSIDE,
        available=outside.not_allowed,
        fields=(*given, *fields),
        sample=sample,
    )


def _row(ctx, params, source):
    return connections.ready(ctx.author.id, params["connection"], source)


def _cell(value):
    """A value as one cell can hold it."""
    return value if value is None or isinstance(value, bool | int | float | str) else values.as_text(value)


def _placed(cells, titles):
    """`{position: value}` for the cells by the titles of their columns."""
    names = [values.as_text(title).strip().casefold() for title in titles]
    found = {}
    for cell in cells:
        name = cell["column"].strip().casefold()
        if name not in names:
            raise Failed("no_such_column", cell["column"])
        found[names.index(name)] = _cell(cell["value"])
    return found


def _as_line(cells, titles):
    """Whole rows, where None leaves a cell as it is."""
    placed = _placed(cells, titles)
    return [placed.get(i) for i in range(len(titles))]


def _told(titles, lines):
    """Each row by the titles of its columns. A column without a title has none here either."""
    names = [values.as_text(title).strip() for title in titles]
    rows = [{name: value for name, value in zip(names, line) if name} for line in lines]
    return {"rows": rows, "count": len(rows)}


# Google Sheets.


def _range(sheet, cells=""):
    name = "'" + sheet.replace("'", "''") + "'"
    return quote(f"{name}!{cells}" if cells else name, safe="")


def _letters(position):
    """The name of a column: 0 is A, 26 is AA."""
    found = ""
    position += 1
    while position:
        position, rest = divmod(position - 1, 26)
        found = chr(65 + rest) + found
    return found


def _sheet_values(row, params, cells=""):
    query = urlencode({"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "FORMATTED_STRING"})
    told = connections.ask(row, "GET", f"{SHEETS}/{params['file']}/values/{_range(params['sheet'], cells)}?{query}")
    return told.get("values") or []


def _titles(lines):
    if not lines or not lines[0]:
        raise Bad("no_titles")
    return lines[0]


@_step("sheets_append", GOOGLE, "table-2", (SHEET, CELLS), {"row": 5})
def sheets_append(ctx, params):
    row = _row(ctx, params, GOOGLE)
    line = _as_line(params["cells"], _titles(_sheet_values(row, params, "1:1")))
    address = f"{SHEETS}/{params['file']}/values/{_range(params['sheet'], 'A1')}:append"
    query = "valueInputOption=RAW&insertDataOption=INSERT_ROWS"
    told = connections.ask(row, "POST", f"{address}?{query}", {"values": [line]})
    where = re.search(r"!\$?[A-Z]+\$?(\d+)", str((told.get("updates") or {}).get("updatedRange")))
    return {"row": int(where[1]) if where else None}


@_step(
    "sheets_update",
    GOOGLE,
    "table-2",
    (
        SHEET,
        Field("column", "text", required=True, most=200),
        Field("is", "text", required=True, templated=True, keep=True),
        CELLS,
    ),
    {"updated": True, "row": 5},
)
def sheets_update(ctx, params):
    """The first row with this value. When there is none, nothing is changed."""
    if params["is"] in (None, ""):
        raise Bad("required", "is")
    row = _row(ctx, params, GOOGLE)
    lines = _sheet_values(row, params)
    titles = _titles(lines)
    [position] = _placed([{"column": params["column"], "value": None}], titles)
    placed = _placed(params["cells"], titles)
    for number, line in enumerate(lines[1:], 2):
        if position < len(line) and logic.is_same(line[position], params["is"]):
            break
    else:
        return {"updated": False, "row": None}
    sheet = "'" + params["sheet"].replace("'", "''") + "'"
    data = [
        # An empty text empties the cell, and null would leave it.
        {"range": f"{sheet}!{_letters(at)}{number}", "values": [["" if value is None else value]]}
        for at, value in placed.items()
    ]
    body = {"valueInputOption": "RAW", "data": data}
    connections.ask(row, "POST", f"{SHEETS}/{params['file']}/values:batchUpdate", body)
    return {"updated": True, "row": number}


@_step(
    "sheets_read",
    GOOGLE,
    "table-2",
    (SHEET, Field("range", "text", most=50), Field("titles", "switch", default=True), LIMIT),
    ROWS,
)
def sheets_read(ctx, params):
    lines, limit = _sheet_values(_row(ctx, params, GOOGLE), params, params["range"].strip()), int(params["limit"])
    if params["titles"] and lines:
        return _told(_titles(lines), lines[1 : limit + 1])
    return {"rows": lines[:limit], "count": len(lines[:limit])}


# Excel, in OneDrive or SharePoint. It is read and written through a table, which has its titles itself.


def _table(row, params):
    share = base64.urlsafe_b64encode(params["file"].encode()).decode().rstrip("=")
    file = connections.ask(row, "GET", f"{GRAPH}/shares/u!{share}/driveItem?$select=id,parentReference")
    drive = (file.get("parentReference") or {}).get("driveId")
    if not drive or not file.get("id"):
        raise Bad("bad_file", "file")
    table = quote(params["table"], safe="")
    address = f"{GRAPH}/drives/{quote(drive, safe='')}/items/{quote(file['id'], safe='')}/workbook/tables/{table}"
    columns = connections.ask(row, "GET", f"{address}/columns?$select=name").get("value") or []
    return address, [column.get("name") for column in columns]


@_step("excel_append", MICROSOFT, "sheet", (TABLE, CELLS), {"row": 4})
def excel_append(ctx, params):
    row = _row(ctx, params, MICROSOFT)
    address, titles = _table(row, params)
    line = [_no_formula(value) for value in _as_line(params["cells"], titles)]
    told = connections.ask(row, "POST", f"{address}/rows/add", {"index": None, "values": [line]})
    index = told.get("index")
    # The place in the table, where the first row below the titles is 1.
    return {"row": index + 1 if isinstance(index, int) else None}


def _no_formula(value):
    """Excel reads a text as if somebody typed it. The sign in front keeps it a text, and is not shown."""
    is_formula = isinstance(value, str) and value.lstrip().startswith(_FORMULA) and values.number(value) is None
    return f"'{value}" if is_formula else value


@_step("excel_read", MICROSOFT, "sheet", (TABLE, LIMIT), ROWS)
def excel_read(ctx, params):
    row = _row(ctx, params, MICROSOFT)
    address, titles = _table(row, params)
    lines = connections.ask(row, "GET", f"{address}/rows?$top={int(params['limit'])}&$select=values").get("value") or []
    return _told(titles, [line["values"][0] for line in lines if line.get("values")])


# Calendars.

EVENT = (
    Field("title", "text", required=True, templated=True),
    Field("start", "date", required=True, templated=True),
    Field("end", "date", templated=True),
    Field("people", "people", templated=True, emails=True),
    Field("text", "long_text", templated=True, most=4000),
    Field("calendar", "text", most=300),
)
MADE = {"id": "a1", "url": "https://calendar.example.com/a1"}


def _times(params):
    """`(start, end)`: two days, the last one not included, or two times. Without an end it takes a day or an hour."""
    start, end = values.moment(params["start"]), values.moment(params["end"]) if params["end"] else None
    is_timed = isinstance(start, datetime)
    if end is None:
        return start, start + (timedelta(hours=1) if is_timed else timedelta(days=1))
    if is_timed != isinstance(end, datetime):
        # A day for one of them and a time for the other: from then on, or until that day is over.
        zone = zones.organization()
        start = start if is_timed else datetime.combine(start, time(), zone)
        end = end if isinstance(end, datetime) else datetime.combine(end + timedelta(days=1), time(), zone)
    elif not is_timed:
        end += timedelta(days=1)
    if end <= start:
        raise Bad("ends_before_start", "end")
    return start, end


def _guests(ctx, params):
    return sorted(people.addresses(ctx, params["people"] or [], people.item_of(ctx)))


@_step("google_event", GOOGLE, "calendar-plus", EVENT, MADE)
def google_event(ctx, params):
    start, end = _times(params)

    def at(when):
        return {"dateTime": when.isoformat()} if isinstance(when, datetime) else {"date": when.isoformat()}

    event = {
        "summary": params["title"],
        "description": params["text"],
        "start": at(start),
        "end": at(end),
        "attendees": [{"email": address} for address in _guests(ctx, params)],
    }
    calendar = quote(params["calendar"].strip() or "primary", safe="")
    told = connections.ask(_row(ctx, params, GOOGLE), "POST", f"{CALENDARS}/{calendar}/events?sendUpdates=all", event)
    return {"id": told.get("id"), "url": told.get("htmlLink")}


@_step("outlook_event", MICROSOFT, "calendar-plus", EVENT, MADE)
def outlook_event(ctx, params):
    start, end = _times(params)

    def at(when):
        # A whole day begins at midnight wherever the calendar is.
        clock = when.astimezone(UTC) if isinstance(when, datetime) else datetime.combine(when, time())
        return {"dateTime": clock.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}

    event = {
        "subject": params["title"],
        "body": {"contentType": "text", "content": params["text"]},
        "start": at(start),
        "end": at(end),
        "isAllDay": not isinstance(start, datetime),
        "attendees": [{"emailAddress": {"address": address}, "type": "required"} for address in _guests(ctx, params)],
    }
    calendar = params["calendar"].strip()
    where = f"calendars/{quote(calendar, safe='')}/events" if calendar else "events"
    told = connections.ask(_row(ctx, params, MICROSOFT), "POST", f"{GRAPH}/me/{where}", event)
    return {"id": told.get("id"), "url": told.get("webLink")}
