# SPDX-License-Identifier: AGPL-3.0-only

"""Requests: sent, agreed to, taken, solved and rated."""

import random
from datetime import timedelta
from uuid import uuid4

from django.utils import timezone

from projectzero.sample import requests


def plan(company):
    chance = random.Random(11)
    for number, wanted in enumerate(requests.ALL):
        moment = company.days.moment(-wanted[2], chance.randint(8, 11), chance.randint(0, 59))
        company.then(min(moment, timezone.now() - timedelta(hours=1)), _send, chance, number, wanted)


def _send(company, chance, number, wanted):
    """Sent, and what comes of it planned from the moment it was sent."""
    kind, who, _, title, answers, result = wanted
    asker, type = company.people[who], company.types[kind[0]][kind[1]]
    form = asker.ours("get", f"portal/types/{type}/")
    questions = [question for section in form["form"]["sections"] for question in section["questions"]]
    given = {
        question["field_id"]: _answer(company, question, value)
        for question, value in zip(questions, answers, strict=False)
        if value is not None
    }
    body = {"type": type, "title": company.t(title), "answers": given}
    request = asker.ours("post", "requests/", body)["id"]
    asker.ours("post", f"requests/{request}/submit/", {"key": uuid4().hex})
    now, solver = timezone.now(), company.people[chance.choice(requests.RESOLVERS[kind[0]])]
    if solver is asker:
        solver = company.head(kind[0])
    came = result[0]
    if came == "cancelled":
        return _soon(company, now, 1, _cancel, asker, request)
    steps = requests.STEPS.get(kind, ())
    if came == "asked":
        # The first of two people has said yes already.
        return _soon(company, now, 3, _decide, request, "approve", "") if len(steps) > 1 and number % 2 else None
    if came in ("no", "back"):
        decision = {"no": "reject", "back": "send_back"}[came]
        return _soon(company, now, 4, _decide, request, decision, company.t(result[1]))
    after = 0
    for _ in steps:
        after += chance.randint(1, 5)
        _soon(company, now, after, _decide, request, "approve", "")
    if came == "open":
        return None
    after += 0.3 + chance.random() * 2
    _soon(company, now, after, _take, solver, request)
    if came == "question":
        _soon(company, now, after + 0.5, _ask_back, solver, request, company.t(result[1]))
    if came in ("done", "solved"):
        after += result[1]
        _soon(company, now, after, _solve, solver, request)
    if came == "done":
        words = company.t(requests.THANKS[number % len(requests.THANKS)])
        _soon(company, now, after + 1 + chance.random() * 3, _thank, asker, request, result[2], words)
    return None


def _answer(company, question, value):
    if question["type"] == "date":
        return str(company.days.day(value))
    if question["type"] == "dropdown":
        option = question["options"][value]
        return option.get("id") or option["key"]
    return value if isinstance(value, bool | int) else company.t(value)


def _soon(company, start, hours, act, *given):
    """So many working hours later. A day has eight, from nine to five."""
    moment, left = start.astimezone(company.days.zone), hours * 60
    while True:
        opens, closes = (moment.replace(hour=hour, minute=0, second=0, microsecond=0) for hour in (9, 17))
        if moment.weekday() in company.days.workdays and moment < closes:
            moment = max(moment, opens)
            if (room := (closes - moment).total_seconds() / 60) > left:
                break
            left -= room
        moment = opens + timedelta(days=1)
    company.then(moment + timedelta(minutes=left), act, *given)


def _decide(company, request, decision, comment):
    for person in company.people.values():
        for row in person.ours("get", "me/approvals/")["results"]:
            if row["id"] == request:
                body = {"decision": decision, "comment": comment}
                asked = row["pz"]["assignment"]["id"]
                return person.ours("post", f"approvals/{asked}/decide/", body)
    raise LookupError(f"Nobody is asked about {request}")


def _cancel(company, asker, request):
    asker.ours("post", f"requests/{request}/cancel/")


def _take(company, solver, request):
    solver.ours("post", f"requests/{request}/take/")


def _ask_back(company, solver, request, text):
    solver.ours("post", f"requests/{request}/comments/", {"body": text, "private": False})
    solver.ours("post", f"requests/{request}/status/", {"status": "waiting_for_requester"})


def _solve(company, solver, request):
    solver.ours("post", f"requests/{request}/status/", {"status": "resolved"})


def _thank(company, asker, request, stars, words):
    asker.ours("post", f"requests/{request}/confirm/")
    asker.ours("post", f"requests/{request}/rating/", {"score": stars, "comment": words})
