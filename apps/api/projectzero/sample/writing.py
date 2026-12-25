# SPDX-License-Identifier: AGPL-3.0-only

"""Docs, notes, meetings, personal tasks, automations, dashboards and the client."""

from datetime import timedelta
from html import escape

from django.utils import timezone

from projectzero.ins import ready_made
from projectzero.sample import office
from projectzero.sample import people as cast


def plan(company):
    for code, who, day, title, lines in office.DOCS:
        company.then(company.days.moment(day, 11), _write, code, who, title, lines)
    for number, (who, text) in enumerate(office.NOTES):
        company.then(company.days.moment(-6 + number, 8, 30), _note, who, text)
    for number, meeting in enumerate(office.MEETINGS):
        company.then(company.days.moment(min(meeting[2], 0) - 3, 12, number), _meet, meeting)
    company.then(company.days.moment(-34, 10), _client)
    for number, row in enumerate(office.PERSONAL):
        company.then(company.days.moment(-3, 8, number), _remember, row)
    for row in office.AUTOMATIONS:
        company.then(company.days.moment(row[2], 10, 15), _automate, row)
    for day in range(office.AUTOMATIONS[0][2], 1):
        company.then(company.days.moment(day, 16, 45), _approve, office.SIGNS_OFF)


def _write(company, code, who, title, lines):
    html, open_list = [], False
    for line in lines:
        text = company.t(line)
        kind = {"- ": "li", "# ": "h2"}.get(text[:2], "p")
        if open_list != (kind == "li"):
            open_list = not open_list
            html.append("<ul>" if open_list else "</ul>")
        inner = escape(text if kind == "p" else text[2:])
        html.append(f"<li><p>{inner}</p></li>" if kind == "li" else f"<{kind}>{inner}</{kind}>")
    if open_list:
        html.append("</ul>")
    body = {"name": company.t(title), "description_html": "".join(html), "access": 0}
    company.people[who].plane("post", f"projects/{company.projects[code]}/pages/", body)


def _note(company, who, text):
    colors = ("teal", "peach", "light-blue", "green", "purple")
    body = {
        "description_html": f"<p>{escape(company.t(text))}</p>",
        "background_color": colors[len(company.t(text)) % len(colors)],
    }
    company.people[who].plane("post", "stickies/", body)


def _meet(company, meeting):
    code, who, day, hour, minutes, title, where, others = meeting
    person, start = company.people[who], company.days.moment(day, hour)
    if day == 0 and start < timezone.now():
        # The one of today is still to come, whatever the hour is.
        start = company.days.moment(1, hour)
    guests = [company.people[key].user for key in (who, *others)]
    body = {"name": company.t(title), "assignee_ids": [person.id]}
    made = person.plane("post", f"projects/{company.projects[code]}/issues/", body)["id"]
    body = {
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(minutes=minutes)).isoformat(),
        "place": company.t(where),
        "people": [{"name": them.display_name, "email": them.email} for them in guests],
    }
    person.ours("put", f"items/{made}/meeting/", body)
    if day < 0:
        company.then(start + timedelta(minutes=minutes + 5), _took_place, person, code, made)


def _took_place(company, person, code, meeting):
    body = {"state_id": company.projects[f"{code}/states"]["completed"]}
    person.plane("patch", f"projects/{company.projects[code]}/issues/{meeting}/", body)


def _client(company):
    owner, row = company.people[cast.OWNER], office.CLIENT
    contacts = [
        {"name": company.t(name), "role": company.t(role), "email": mail} for name, role, mail in row["contacts"]
    ]
    body = {"name": company.t(row["name"]), "notes": company.t(row["notes"]), "contacts": contacts}
    client = owner.ours("post", "clients/", body)["id"]
    owner.ours("put", f"projects/{company.projects[row['project']]}/clients/", {"clients": [client]})


def _remember(company, row):
    who, title, due, done = row
    body = {"title": company.t(title), "due_on": str(company.days.day(due)), "done": done}
    company.people[who].ours("post", "me/personal-tasks/", body)


def _automate(company, row):
    (kind, key), who, _, example, chosen = row
    person, place = company.people[who], {kind: getattr(company, f"{kind}s")[key]}
    flow = person.ours("post", "automation/flows/", {"place": place, "example": example})
    asked = [{"person": company.people[one].id} for one in chosen]
    for node in flow["graph"]["nodes"]:
        for name in ("to", "people"):
            if node["params"].get(name) == []:
                node["params"][name] = asked
    here = f"automation/flows/{flow['id']}/"
    flow = person.ours("patch", here, {"graph": flow["graph"], "updated_at": flow["updated_at"]})
    person.ours("post", f"{here}publish/", {"updated_at": flow["updated_at"]})


def _approve(company, who):
    person = company.people[who]
    for question in person.ours("get", "automation/approvals/")["results"]:
        person.ours("post", f"automation/approvals/{question['id']}/", {"approve": True})


def finish(company):
    """What is there now, without a history."""
    for who, keys in {cast.OWNER: ("leadership", "requests-overview"), "nour": ("project-overview", "my-work")}.items():
        person = company.people[who]
        person.ours("get", "dashboards/?tab=ready_made")
        for key in keys:
            name = {company.language: ready_made.TEMPLATES[key]["name"][company.language]}
            person.ours("post", f"dashboards/{ready_made.IDS[key]}/copy/", {"name": name})
