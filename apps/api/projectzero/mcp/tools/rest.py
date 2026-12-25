# SPDX-License-Identifier: AGPL-3.0-only

"""The account of the token, people, time, meetings, dashboards and what is reported about them."""

from datetime import date, datetime, timedelta
from uuid import uuid4

from projectzero.ai.spelling import DIGITS, same_spelling
from projectzero.core import zones
from projectzero.mcp.calls import Stop, may
from projectzero.mcp.names import id_in, local
from projectzero.mcp.tools.kinds import (
    HANDLERS,
    NAMES,
    PAGE,
    WORDS,
    WORDS_OR_NOTHING,
    handles,
    listed,
    more,
    offered,
    page_of,
)
from projectzero.mcp.tools.work import BY_CODE, PROJECT, ref_of

CALENDAR = "GET meetings/calendar"
# The longest the server gives at once, with today near its beginning.
BEFORE, AFTER = timedelta(days=31), timedelta(days=61)
CARDS = 12


@handles("read", "me", 'ref = "me": who you are here, what this token may do, and its projects')
def read_me(names, given):
    me, token = names.me, names.me["token"]
    content = {
        "account": me["display_name"],
        "organization": me["organization"]["name"],
        "token": token["name"],
        "projects": [{"ref": row["code"], "name": row["name"]} for row in names.projects]
        if may("GET", "tree") and may("GET", PROJECT)
        else None,
    }
    return {
        "you_are": "signed in with an access token, with the rights of its account",
        "areas": token["areas"],
        "limited_to": "the projects below and nothing else" if token["places"] else None,
        "tools": {tool: list(offered(tool)) for tool in HANDLERS if offered(tool)},
        "language": me["locale"],
        "time_zone": me["organization"]["timezone"],
        "content": content,
    }


# People


@handles("find", "person", "in = project or department; text = part of the name", "GET members")
def find_people(names, given):
    where, word = given.get("in"), same_spelling(given.get("text") or "")
    rows = names.get("members")
    if where:
        ids = _people_in(names, where)
        rows = [row for row in rows if str(row["member"]["id"]) in ids]
    found = [row for row in rows if word in same_spelling(row["member"]["display_name"])]
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [
            {
                "ref": f"person:{row['member']['id']}",
                "name": row["member"]["display_name"],
                "email": row["member"].get("email"),
                "manager": row["pz"]["manager"] and row["pz"]["manager"]["display_name"],
                "departments": [one["label"] for one in row["pz"].get("departments", ())],
            }
            for row in found[start : start + PAGE]
        ],
        "total": len(found),
        "next": more("find", given, len(found) > start + PAGE),
    }


def _people_in(names, where):
    if may("GET", PROJECT):
        for row in names.projects:
            if same_spelling(where) in (same_spelling(row["code"]), same_spelling(row["name"])):
                return {str(one["member"]) for one in names.get(f"projects/{row['id']}/members")}
    found = names.get(f"departments/{names.department(where)['id']}/members")
    return {str(row["id"]) for row in found["results"]}


@handles("find", "department", "those you are in or manage; text = part of the name", "GET departments")
def find_departments(names, given):
    rows = names.get("departments")["results"]
    return {
        "content": [
            {"ref": row["code"], "name": row["name"]["label"], "people": row["member_count"]}
            for row in rows
            if same_spelling(given.get("text") or "") in same_spelling(f"{row['name']['label']} {row['code']}")
        ]
    }


# Time

TIME = {"minutes": {"type": "integer", "minimum": 1}, "date": {"type": "string", "format": "date"}}


@handles(
    "create",
    "time_entry",
    "in = work item; text = note; without a date it is today",
    "POST work-items/<uuid:issue_id>/time",
    f"GET {BY_CODE}",
    fields=TIME,
)
def create_time(names, given):
    if not given.get("in"):
        raise Stop("in is missing: time on which work item?", "Give its reference, such as CAFE-12.")
    fields, item = given["fields"], names.item(given["in"])
    if "minutes" not in fields:
        raise Stop("minutes is missing in fields.")
    body = {
        "minutes": fields["minutes"],
        # The day where the person is, by which the server also says what lies in the future.
        "entry_date": fields.get("date") or zones.today(names.calls.request.user).isoformat(),
        "note": given.get("text") or "",
    }
    made = names.calls.ask("POST", f"work-items/{item['id']}/time", body=body)
    return {"content": {"ref": f"time_entry:{made['id']}", "on": ref_of(names, item), **_time(made)}}


def _time(entry):
    return {"date": entry["entry_date"], "minutes": entry["minutes"], "note": entry["note"]}


@handles("change", "time_entry", "text = note", "PATCH time/entries/<uuid:entry_id>", fields=TIME)
def change_time(names, given):
    fields, id = given["fields"], id_in(given["ref"])
    if not id:
        raise Stop("This is not a time entry.", "Its ref looks like time_entry:<ID>. read a work item of yours for it.")
    body = {"minutes": fields.get("minutes"), "entry_date": fields.get("date"), "note": given.get("text")}
    body = {name: value for name, value in body.items() if value is not None}
    made = names.calls.ask("PATCH", f"time/entries/{id}", body=body)
    return {"content": {"ref": f"time_entry:{made['id']}", **_time(made)}}


@handles("find", "time_entry", "in = work item", "GET work-items/<uuid:issue_id>/time", f"GET {BY_CODE}")
def find_time(names, given):
    if not given.get("in"):
        raise Stop("in is missing: time on which work item?", 'Your own week is report with kind="time".')
    item = names.item(given["in"])
    found = names.calls.get(f"work-items/{item['id']}/time")
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [
            {
                "ref": f"time_entry:{row['id']}",
                "by": names.called([row["user_id"]], item["project_id"])[0],
                **_time(row),
            }
            for row in found["entries"][start : start + PAGE]
        ],
        "total": found["count"],
        "total_minutes": found["total_minutes"],
        "next": more("find", given, len(found["entries"]) > start + PAGE),
    }


@handles("report", "time", "your own week; from = its first day", "GET time/week")
def report_time(names, given):
    week = names.calls.get("time/week", start=given.get("from"))
    return {
        "content": [
            {
                **_worked_on(row["item"]),
                "minutes": dict(zip(week["days"], row["minutes"], strict=True)),
                "total": row["total"],
            }
            for row in week["rows"]
        ],
        "from": week["start"],
        "total_minutes": week["total"],
    }


def _worked_on(item):
    """Without a name when it is closed to the person now, or when the token is for time alone."""
    if not item or not item["name"]:
        return {"title": "(not open to you)"}
    return {"ref": f"{item['project_identifier']}-{item['sequence_id']}", "title": item["name"]}


@handles("report", "workload", "who is planned for how much; page = weeks ahead", "GET workload")
def report_workload(names, given):
    found = names.calls.get("workload", by="day", period=page_of(given) - 1)
    return {
        "content": [
            {
                "person": row["person"]["display_name"],
                "available_minutes": sum(cell["available"] for cell in row["cells"]),
                "planned_minutes": sum(cell["planned"] + cell["other"] for cell in row["cells"]),
                "without_due_date": row["undated"] or None,
                "without_estimate": row["unestimated"] or None,
            }
            for row in found["people"]
        ],
        "from": found["from"],
        "to": found["to"],
        "next": f"There are {found['count']} people. call_api GET workload with page has the others."
        if found["next"]
        else None,
    }


# Projects and requests in figures


@handles(
    "report",
    "project",
    "in = project, or leave it out for all: progress, health, dates and money",
    "GET projects/overview",
)
def report_projects(names, given):
    rows = names.calls.get("projects/overview")["results"]
    if given.get("in"):
        rows = [
            names.pick(
                "project",
                given["in"],
                rows,
                lambda row: (row["name"], row["identifier"]),
                ref=lambda row: row["identifier"],
            )
        ]
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [
            {
                "ref": row["identifier"],
                "name": row["name"],
                "manager": row["manager"] and row["manager"]["name"],
                "done": row["done"],
                "total": row["total"],
                "late": row["late"],
                "starts": row["starts"],
                "ends": row["ends"],
                "health": row["health"]["status"],
                "money": row["money"] and {key: row["money"][key] for key in ("amount", "spent", "currency")},
            }
            for row in rows[start : start + PAGE]
        ],
        "next": more("report", given, len(rows) > start + PAGE),
    }


@handles("report", "requests", "how many requests wait, by type and department", "GET me/requests-overview")
def report_requests(names, given):
    rows = names.calls.get("me/requests-overview")["results"]
    return {"content": [{key: value for key, value in row.items() if key != "id"} for row in rows]}


# Meetings


def _calendar(names, start, end):
    return names.calls.get("meetings/calendar", start=_moment(start), end=_moment(end))["results"]


def _moment(text):
    """With the time zone of the organization, if the agent wrote none."""
    try:
        moment = datetime.fromisoformat(str(text).strip().translate(DIGITS))
    except ValueError:
        raise Stop("A time in fields cannot be read.", "Write it like 2026-03-31T14:30.") from None
    return (moment if moment.tzinfo else moment.replace(tzinfo=zones.organization())).isoformat()


@handles("find", "meeting", "from, to = days, the next two weeks if left out; text = part of the title", CALENDAR)
def find_meetings(names, given):
    first = date.fromisoformat(given["from"]) if given.get("from") else zones.today()
    last = date.fromisoformat(given["to"]) if given.get("to") else first + timedelta(days=14)
    if not timedelta() <= last - first <= timedelta(days=92):
        raise Stop("to must be after from, by 92 days at most.")
    word = same_spelling(given.get("text") or "")
    rows = [row for row in _calendar(names, first, last + timedelta(days=1)) if word in same_spelling(row["title"])]
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [_meeting(row) for row in rows[start : start + PAGE]],
        "from": first,
        "to": last,
        "total": len(rows),
        "next": more("find", given, len(rows) > start + PAGE),
    }


def _meeting(row):
    return {
        "ref": f"meeting:{row['id']}",
        "title": row["title"],
        "starts": local(row["starts_at"]),
        "ends": local(row["ends_at"]),
        "place": row["place"],
        "join_url": row["join_url"],
        "host": row["host"] and row["host"]["name"],
        "attendees": [one["name"] for one in row["attendees"]],
        "cancelled": row["cancelled"] or None,
        "you_may_change_it": row["can_edit"] or None,
        "work_item": row["item_key"],
    }


def _one_meeting(names, ref):
    today = zones.today()
    rows = _calendar(names, today - BEFORE, today + AFTER)
    return names.pick("meeting", ref, rows, lambda row: (row["title"],))


@handles(
    "read",
    "meeting",
    "with its notes; from a month ago to two months ahead",
    CALENDAR,
    "GET meetings/<uuid:meeting_id>/notes",
)
def read_meeting(names, given):
    row = _one_meeting(names, given["ref"])
    status, notes = names.calls.send("GET", f"meetings/{row['id']}/notes")
    if status >= 400:
        return {"content": _meeting(row)}  # Who only sees the calendar of somebody else does not read them.
    told = {name: notes[name] for name in ("description", "agenda", "outcomes")}
    return {"content": {**_meeting(row), **told, "actions": [one["text"] for one in notes["actions"]]}}


MEETING = {
    "starts": WORDS,
    "ends": WORDS,
    "place": WORDS_OR_NOTHING,
    "join_url": WORDS_OR_NOTHING,
    "attendees": NAMES,
}


@handles("create", "meeting", "", "POST meetings/calendar", fields=MEETING)
def create_meeting(names, given):
    fields = given["fields"]
    if missing := [name for name in ("starts", "ends") if not fields.get(name)]:
        raise Stop(f"{' and '.join(missing)} missing in fields.", "Write times like 2026-03-31T14:30.")
    body = {"id": str(uuid4()), "title": given.get("title") or "", **_details(names, fields)}
    return {"content": _meeting(names.calls.ask("POST", "meetings/calendar", body=body))}


@handles("change", "meeting", "your own", CALENDAR, "PUT meetings/calendar/<uuid:meeting_id>", fields=MEETING)
def change_meeting(names, given):
    fields, row = given["fields"], _one_meeting(names, given["ref"])
    body = {
        "title": given.get("title") or row["title"],
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
        "place": row["place"],
        "join_url": row["join_url"],
        "attendee_ids": [one["id"] for one in row["attendees"] if one["id"]],
        **_details(names, fields),
    }
    return {"content": _meeting(names.calls.ask("PUT", f"meetings/calendar/{row['id']}", body=body))}


def _details(names, fields):
    found = {}
    for name, value in fields.items():
        match name:
            case "starts" | "ends":
                found[f"{name}_at"] = _moment(value)
            case "attendees":
                found["attendee_ids"] = [_attendee(names, one) for one in listed(value)]
            case _:
                found[name] = value or ""
    return found


def _attendee(names, wanted):
    if id := id_in(wanted):
        return id
    rows = names.calls.get("meetings/people", q=wanted)["results"]
    # There they have their full name, and everywhere else the one that they chose.
    called = names.people()
    return names.pick("person", wanted, rows, lambda row: (row["name"], called.get(row["id"])))["id"]


# Dashboards


def _dashboards(names):
    return names.get("dashboards")["results"]


def _dashboard_id(names, wanted):
    return (
        id_in(wanted)
        or names.pick(
            "dashboard",
            wanted,
            _dashboards(names),
            lambda row: (row["name"]["label"], row["name"]["en"], row["name"]["ar"]),
        )["id"]
    )


@handles("find", "dashboard", "text = part of its name", "GET dashboards")
def find_dashboards(names, given):
    word = same_spelling(given.get("text") or "")
    rows = [row for row in _dashboards(names) if word in same_spelling(row["name"]["label"])]
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [
            {
                "ref": f"dashboard:{row['id']}",
                "name": row["name"]["label"],
                "about": row["description"],
                "owner": row["owner"] and row["owner"]["display_name"],
                "cards": row["card_count"],
            }
            for row in rows[start : start + PAGE]
        ],
        "total": len(rows),
        "next": more("find", given, len(rows) > start + PAGE),
    }


@handles("read", "dashboard", "which cards it has", "GET dashboards/<uuid:dashboard_id>")
def read_dashboard(names, given):
    row = names.calls.get(f"dashboards/{_dashboard_id(names, given['ref'])}")
    return {
        "content": {
            "ref": f"dashboard:{row['id']}",
            "name": row["name"]["label"],
            "about": row["description"],
            "cards": [{"title": card["title"], "kind": card["kind"]} for card in row["cards"]],
        },
        "next": 'The figures: report with kind="dashboard" and in = this ref.',
    }


@handles(
    "report",
    "dashboard",
    "in = dashboard: the figures on its cards; text = part of a card's title",
    "GET dashboards/<uuid:dashboard_id>",
    "POST dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data",
)
def report_dashboard(names, given):
    if not given.get("in"):
        raise Stop("in is missing: which dashboard?", 'Look with find, kind="dashboard".')
    row = names.calls.get(f"dashboards/{_dashboard_id(names, given['in'])}")
    word = same_spelling(given.get("text") or "")
    cards = [
        card for card in row["cards"] if card["kind"] not in ("group", "text") and word in same_spelling(card["title"])
    ]
    start = (page_of(given) - 1) * CARDS
    return {
        "content": [
            {"card": card["title"], **_figures(names, f"dashboards/{row['id']}/cards/{card['id']}/data")}
            for card in cards[start : start + CARDS]
        ],
        "total": len(cards),
        "next": more("report", given, len(cards) > start + CARDS),
    }


def _figures(names, path):
    status, data = names.calls.send("POST", path, body={})
    if status >= 400 or data.get("error"):
        return {"not_shown": (data.get("error") if status < 400 else None) or "closed"}
    measures = [one["label"] for one in data.get("measures") or ()]
    return {
        "measures": measures,
        "groups": [{"name": one.get("label"), "values": one["values"]} for one in (data.get("groups") or ())[:40]],
        "total": (data.get("total") or {}).get("values"),
        "rows": (data.get("rows") or ())[:20],
        "note": data.get("report_note"),
    }


@handles("create", "dashboard", "an empty one with this title", "POST dashboards")
def create_dashboard(names, given):
    if not given.get("title"):
        raise Stop("title is missing.")
    made = names.calls.ask("POST", "dashboards", body={"name": _named(given["title"])})
    return {
        "content": {"ref": f"dashboard:{made['id']}", "name": made["name"]["label"]},
        "next": 'It has no cards yet. look_up_api "dashboard cards" says how to add one.',
    }


def _named(title, before=None):
    """In the language it is written in. The name in the other one stays."""
    language = "ar" if any("\u0600" <= letter <= "\u06ff" for letter in title) else "en"
    kept = before or {"en": "", "ar": ""}
    return {"en": kept["en"], "ar": kept["ar"], language: title}


@handles("change", "dashboard", "text = what it is for", "PATCH dashboards/<uuid:dashboard_id>")
def change_dashboard(names, given):
    id, body = _dashboard_id(names, given["ref"]), {}
    if given.get("title"):
        body["name"] = _named(given["title"], names.calls.get(f"dashboards/{id}")["name"])
    if "text" in given:
        body["description"] = given["text"]
    row = names.calls.ask("PATCH", f"dashboards/{id}", body=body)
    return {"content": {"ref": f"dashboard:{row['id']}", "name": row["name"]["label"]}}
