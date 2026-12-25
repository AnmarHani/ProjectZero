# SPDX-License-Identifier: AGPL-3.0-only

"""Projects: tasks that are started and finished, hours, comments and money."""

import random
from datetime import datetime, time, timedelta
from html import escape

from django.utils import timezone

from projectzero.core.permissions import PROJECT
from projectzero.org import changes, grants, roles
from projectzero.sample import people as cast
from projectzero.sample import projects
from projectzero.sample.company import CURRENCY, only


def plan(company):
    chance = random.Random(7)
    for number, project in enumerate(projects.ALL):
        first = min(project.get("since", 0), *(task[3] for task in project["tasks"] if task[3] is not None))
        company.then(company.days.moment(first - 3, 9, number), _start_project, project)
        for task in project["tasks"]:
            _plan_task(company, chance, project, task, first)
    for code, day, who, words in ((row[0], row[2], row[3], row) for row in projects.COMMENTS):
        hour, minute = chance.randint(9, 15), chance.randint(0, 59)
        company.then(company.days.moment(day, hour, minute), _comment, code, words[1], who, words[4])
    _plan_lead(company, chance)
    for budget in projects.BUDGETS:
        first = min(day for _, _, day in budget[2])
        company.then(company.days.moment(first - 1, 12), _budget, budget)
        for name, amount, day in budget[2]:
            company.then(company.days.moment(day, 13), _expense, budget[0], name, amount, day)


def _plan_task(company, chance, project, task, first):
    key, _, who, start, due, state, more = task
    days, code = company.days, project["code"]
    done = -state if isinstance(state, int) else None
    begun = start if start is not None and (done is not None or state == "started") else None
    if begun is not None:
        company.then(days.moment(min(begun, 0), 9, 5 + chance.randint(0, 40)), _move, code, key, who, "started")
        last = -done if done is not None else 0
        if not more.get("milestone"):
            _plan_hours(company, chance, code, key, who, begun, last)
    if done is not None:
        moment = days.moment(-done, 15, chance.randint(0, 59))
        company.then(min(moment, timezone.now()), _move, code, key, who, "completed")


def _plan_hours(company, chance, code, task, who, first, last):
    for day in company.days.between(first, min(last, 0)):
        if chance.random() < 0.25:
            continue
        minutes = chance.choice((45, 60, 90, 120, 150, 180, 240))
        note = chance.choice(projects.NOTES) if chance.random() < 0.3 else None
        moment = datetime.combine(day, time(16, chance.randint(0, 59)), company.days.zone)
        company.then(moment, _log, code, task, who, day, minutes, note)


def _plan_lead(company, chance):
    """Who runs the project has a hand in everything, every day."""
    for number, day in enumerate(company.days.between(-20, 0)):
        for hour, task in ((11, "trial"), (15, ("tables", "space")[number % 2])):
            minutes, moment = chance.choice((30, 45, 60, 90)), datetime.combine(day, time(hour, 30), company.days.zone)
            note = chance.choice(projects.NOTES) if number % 3 == 0 else None
            company.then(moment, _log, "CAFE", task, "nour", day, minutes, note)


def _start_project(company, project):
    lead, code = company.people[project["lead"]], project["code"]
    department = next(key for key, (own, _) in cast.DEPARTMENTS.items() if own == project["department"])
    icon, color = project["icon"]
    body = {
        "name": company.t(project["name"]),
        "identifier": code,
        "description": company.t(project["about"]),
        "logo_props": {"in_use": "icon", "icon": {"name": icon, "color": color}},
        "project_lead": lead.id,
        "kind": project.get("kind", "project"),
        "department": company.departments[department],
    }
    made = company.head(department).plane("post", "projects/", body)["id"]
    company.projects[code] = made
    owner = company.people[cast.OWNER]
    with changes.change(owner.user, "Sample") as ch:
        grants.give(ch, roles.builtin("editor"), only(company, *project["team"]), {PROJECT: made})
    here = f"projects/{made}/"
    features = {"is_time_tracking_enabled": True, "page_view": True, "issue_views_view": True}
    if project.get("kind") != "list":
        features |= {"cycle_view": True, "module_view": True}
    lead.plane("patch", here, features)
    states = {}
    for state in lead.plane("get", f"{here}states/"):
        states.setdefault(state["group"], state["id"])
    company.projects[f"{code}/states"] = states
    groups = _groups(company, lead, here, project)
    milestone = _milestone(lead, made) if any(task[6].get("milestone") for task in project["tasks"]) else None
    for task in project["tasks"]:
        _add_task(company, lead, project, task, groups, milestone)
    links = [(key, before) for key, *_, more in project["tasks"] for before in more.get("after", ())]
    for key, before in links:
        body = {"relation_type": "blocked_by", "issues": [company.tasks[code, before]]}
        lead.plane("post", f"{here}issues/{company.tasks[code, key]}/issue-relation/", body)


def _groups(company, lead, here, project):
    """Its labels, modules and cycles, by their name in this list."""
    groups, days = {}, company.days
    tasks = project["tasks"]
    colors = iter(("#e5484d", "#6d28d9", "#0369a1", "#15803d"))
    for label in dict.fromkeys(name for *_, more in tasks for name in more.get("labels", ())):
        groups[label] = lead.plane("post", f"{here}issue-labels/", {"name": company.t(label), "color": next(colors)})[
            "id"
        ]
    for module in dict.fromkeys(more["module"] for *_, more in tasks if "module" in more):
        own = [task for task in tasks if task[6].get("module") == module]
        body = {
            "name": company.t(module),
            "start_date": str(days.day(min(task[3] for task in own))),
            "target_date": str(days.day(max(task[4] for task in own))),
            "status": "in-progress",
        }
        groups[module] = lead.plane("post", f"{here}modules/", body)["id"]
    for name, first, last in project.get("cycles", ()):
        body = {
            "name": company.t(name),
            "start_date": str(days.day(first)),
            "end_date": str(days.day(last)),
            "project_id": here.split("/")[1],
        }
        groups[name] = lead.plane("post", f"{here}cycles/", body)["id"]
    return groups


def _milestone(lead, project):
    known = lead.ours("get", f"projects/{project}/task-types/")
    rows = known["results"] if isinstance(known, dict) else known
    if there := next((row for row in rows if row.get("is_milestone")), None):
        return there["id"]
    body = {"name_en": "Milestone", "name_ar": "معلم رئيسي", "is_milestone": True}
    return lead.ours("post", f"projects/{project}/task-types/", body)["id"]


def _add_task(company, lead, project, task, groups, milestone):
    key, name, who, first, last, state, more = task
    code, days = project["code"], company.days
    here = f"projects/{company.projects[code]}/"
    states = company.projects[f"{code}/states"]
    # Nobody starts a task before its day, so all of them begin as planned.
    waiting = "backlog" if state == "backlog" else "unstarted"
    body = {
        "name": company.t(name),
        "state_id": states.get(waiting) or states["unstarted"],
        "priority": more.get("priority", "none"),
        "assignee_ids": [company.people[who].id] if who else [],
        "label_ids": [groups[label] for label in more.get("labels", ())],
        "start_date": None if first is None else str(days.day(first)),
        "target_date": None if last is None else str(max(days.day(first), days.day(last))),
        "description_html": f"<p>{escape(company.t(more['about']))}</p>" if "about" in more else "<p></p>",
    }
    if "under" in more:
        body["parent_id"] = company.tasks[code, more["under"]]
    made = lead.plane("post", f"{here}issues/", body)["id"]
    company.tasks[code, key] = made
    if more.get("milestone"):
        lead.ours("put", f"projects/{company.projects[code]}/items/{made}/task-type/", {"type_id": milestone})
    if "module" in more:
        lead.plane("post", f"{here}modules/{groups[more['module']]}/issues/", {"issues": [made]})
    if "cycle" in more:
        lead.plane("post", f"{here}cycles/{groups[more['cycle']]}/cycle-issues/", {"issues": [made]})
    _estimate(company, lead, made, f"{code}-{key}", None if more.get("milestone") else first, last)


def _estimate(company, lead, made, name, first, last):
    """How long it should take. One in eight is left open, as it is in life."""
    chance = random.Random(name)
    if None not in (first, last) and chance.random() > 0.125:
        workdays = len(list(company.days.between(first, max(first, last)))) or 1
        lead.ours("put", f"items/{made}/effort/", {"minutes": workdays * chance.choice((120, 180, 240, 300))})


def _move(company, code, task, who, group):
    body = {"state_id": company.projects[f"{code}/states"][group]}
    company.people[who].plane("patch", f"projects/{company.projects[code]}/issues/{company.tasks[code, task]}/", body)


def _log(company, code, task, who, day, minutes, note):
    body = {"entry_date": str(day), "minutes": minutes, "note": company.t(note) if note else ""}
    company.people[who].ours("post", f"items/{company.tasks[code, task]}/time/", body)


def _comment(company, code, task, who, words):
    body = {"comment_html": f"<p>{escape(company.t(words))}</p>"}
    here = f"projects/{company.projects[code]}/issues/{company.tasks[code, task]}/comments/"
    company.people[who].plane("post", here, body)


def _budget(company, budget):
    code, amount, _, rates = budget
    owner, here = company.people[cast.OWNER], f"projects/{company.projects[code]}/budget/"
    owner.ours("put", here, {"amount": str(amount), "currency": CURRENCY})
    for who, price in rates.items():
        body = {
            "amount": str(price),
            "currency": CURRENCY,
            "starts_on": str(timezone.now().date() - timedelta(days=30)),
            "user_id": company.people[who].id,
        }
        owner.ours("post", f"{here}rates/", body)


def _expense(company, code, name, amount, day):
    body = {
        "amount": str(amount),
        "currency": CURRENCY,
        "spent_on": str(company.days.day(day)),
        "description": company.t(name),
    }
    company.people[cast.OWNER].ours("post", f"projects/{company.projects[code]}/budget/expenses/", body)
