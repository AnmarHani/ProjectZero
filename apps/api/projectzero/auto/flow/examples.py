# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Flows to begin with. What only the reader can choose, such as people, is left open: a problem of the draft."""

from projectzero.auto.flow import steps
from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT

_ALL = {}
WIDTH, HEIGHT = 280, 140
TASKS = (PROJECT, DEPARTMENT, ORGANIZATION)
REQUESTS = (DEPARTMENT, ORGANIZATION)
OVERDUE = {
    "and": [
        {"target_date__relative": "before_today"},
        {"not": {"state_group__in": ["completed", "cancelled"]}},
    ]
}


def example(group, places=TASKS, needs=()):
    """`needs` names what must be there first: the source of a connection, or "ai".

    The function gives `(nodes, edges)`: a node is `(kind, params, column, row)`, and an edge `(from, port, to)` by
    number. `t(name)` is one of its texts."""

    def bind(build):
        _ALL[build.__name__] = (group, places, needs, build)
        return build

    return bind


def _line(*nodes):
    """Steps one after the other."""
    placed = [(kind, params, column, 0) for column, (kind, params) in enumerate(nodes)]
    return placed, [(number, steps.NEXT, number + 1) for number in range(1, len(nodes))]


def _made(key, locale):
    group, places, needs, build = _ALL[key]
    nodes, edges = build(lambda name: i18n.t(f"flows.example.{key}.{name}", locale))
    graph = {
        "nodes": [
            {
                "id": f"n{number}",
                "kind": kind,
                "name": "",
                "x": column * WIDTH,
                "y": row * HEIGHT,
                "params": params,
                "on_error": "stop",
                "retry": {"times": 0, "seconds": 60},
                "off": False,
                "note": "",
            }
            for number, (kind, params, column, row) in enumerate(nodes, 1)
        ],
        "edges": [{"from": f"n{a}", "port": port, "to": f"n{b}"} for a, port, b in edges],
    }
    return {
        "key": key,
        "title": i18n.t(f"flows.example.{key}.title", locale),
        "text": i18n.t(f"flows.example.{key}.text", locale),
        "group": group,
        "places": list(places),
        "steps": [kind for kind, *_ in nodes],
        "needs": list(needs),
        "graph": graph,
    }


def every(locale):
    return [_made(key, locale) for key in _ALL]


def one(key, locale):
    if key not in _ALL:
        raise NotFound()
    return _made(key, locale)


@example("tasks")
def due_tomorrow(t):
    return _line(
        ("task_date", {"key": "target_date", "days": -1, "hour": 9}),
        ("notify", {"to": ["assignees"], "title": t("notice"), "text": "{{ trigger.task.title }}"}),
    )


@example("tasks")
def tell_when_done(t):
    return _line(
        ("task_status_changed", {"from": [], "to": ["group:completed"]}),
        ("notify", {"to": ["creator"], "title": t("notice"), "text": "{{ trigger.task.title }}"}),
    )


@example("tasks")
def nobody_took_it(t):
    unassigned = {"about": "task", "conditions": {"assignee_id__isnull": True}}
    return _line(
        ("task_created", {}),
        ("wait", {"mode": "duration", "duration": {"amount": 2, "unit": "days"}}),
        ("only_if", unassigned),
        ("notify", {"to": [], "title": t("notice"), "text": "{{ trigger.task.code }}: {{ trigger.task.title }}"}),
    )


@example("tasks")
def sign_off(t):
    nodes = [
        ("task_status_changed", {"from": [], "to": ["group:completed"]}, 0, 1),
        ("ask_approval", {"people": [], "title": t("question"), "text": "{{ trigger.task.url }}"}, 1, 1),
        ("task_comment", {"text": t("approved")}, 2, 0),
        ("task_status", {"status": "group:started"}, 2, 1),
        ("task_comment", {"text": t("rejected")}, 3, 1),
        ("notify", {"to": ["assignees"], "title": t("late"), "text": "{{ trigger.task.title }}"}, 2, 2),
    ]
    edges = [
        (1, "next", 2),
        (2, "approved", 3),
        (2, "rejected", 4),
        (4, "next", 5),
        (2, "late", 6),
    ]
    return nodes, edges


@example("tasks")
def urgent_first(t):
    without_date = {"about": "values", "compare": {"all": [{"left": "{{ trigger.task.due_date }}", "op": "empty"}]}}
    urgent = {"about": "task", "conditions": {"priority__in": ["urgent"]}}
    nodes = [
        ("task_created", {}, 0, 0),
        ("only_if", without_date, 1, 0),
        ("if", urgent, 2, 0),
        ("task_update", {"changes": [{"key": "target_date", "value": "{{ today | add_workdays: 1 }}"}]}, 3, 0),
        ("notify", {"to": [], "title": t("notice"), "text": "{{ trigger.task.title }}"}, 4, 0),
        ("task_update", {"changes": [{"key": "target_date", "value": "{{ today | add_workdays: 10 }}"}]}, 3, 1),
    ]
    return nodes, [(1, "next", 2), (2, "next", 3), (3, "yes", 4), (4, "next", 5), (3, "no", 6)]


@example("tasks")
def overdue_reminders(t):
    about = {"item": "{{ loop.item.id }}", "to": ["assignees"], "title": t("notice")}
    nodes = [
        ("manual", {"inputs": []}, 0, 0),
        ("task_find", {"conditions": OVERDUE, "order": "due_date", "limit": 100}, 1, 0),
        ("for_each", {"list": "{{ steps.n2.tasks }}"}, 2, 0),
        ("notify", {**about, "text": "{{ loop.item.title }} ({{ loop.item.due_date }})"}, 3, 0),
    ]
    return nodes, [(1, "next", 2), (2, "next", 3), (3, "each", 4)]


@example("people")
def new_colleague(t):
    inputs = [
        {"key": "name", "label": t("name"), "type": "text", "required": True},
        {"key": "first_day", "label": t("first_day"), "type": "date", "required": True},
    ]

    def task(name, days):
        due = f"{{{{ trigger.inputs.first_day | add_workdays: {days} }}}}"
        return "task_create", {"project": "", "title": f"{t(name)}: {{{{ trigger.inputs.name }}}}", "due_date": due}

    nodes = [
        ("manual", {"inputs": inputs}, 0, 1),
        (*task("account", -3), 1, 0),
        (*task("desk", -1), 1, 1),
        (*task("welcome", 0), 1, 2),
    ]
    return nodes, [(1, "next", 2), (1, "next", 3), (1, "next", 4)]


@example("requests", REQUESTS)
def task_for_request(t):
    given = {"project": "", "title": "{{ trigger.request.code }}: {{ trigger.request.type.name }}"}
    return _line(
        ("request_approved", {}),
        ("task_create", {**given, "text": "{{ trigger.request.url }}"}),
        ("request_note", {"text": f"{t('note')} {{{{ steps.n2.task.url }}}}"}),
    )


@example("requests", REQUESTS)
def sort_requests(t):
    cases = [{"key": "urgent", "is": "urgent"}, {"key": "high", "is": "high"}]
    nodes = [
        ("request_submitted", {}, 0, 1),
        ("switch", {"value": "{{ trigger.request.priority }}", "cases": cases}, 1, 1),
        ("request_assign", {"people": []}, 2, 0),
        ("notify", {"to": [], "title": t("notice"), "text": "{{ trigger.request.title }}"}, 2, 1),
    ]
    return nodes, [(1, "next", 2), (2, "urgent", 3), (2, "high", 4)]


@example("requests", REQUESTS)
def ask_how_it_went(t):
    words = {"subject": t("subject"), "text": f"{t('body')}\n\n{{{{ trigger.request.url }}}}"}
    return _line(
        ("request_resolved", {}),
        ("wait", {"mode": "time", "time": "09:00", "workdays_only": True}),
        ("send_email", {"to": ["creator"], **words}),
    )


@example("tasks")
def weekly_report(t):
    found = {"about": "values", "compare": {"all": [{"left": "{{ steps.n2.count }}", "op": "more", "right": 0}]}}
    line = {"name": "line", "value": "{{ loop.item.code }}: {{ loop.item.title }} ({{ loop.item.due_date }})"}
    text = '{{ steps.n4.results.line | join: "\\n" }}'
    nodes = [
        ("schedule", {"repeat": {"every": "week", "step": 1, "time": "08:00", "weekdays": [6]}}, 0, 0),
        ("task_find", {"conditions": OVERDUE, "order": "due_date", "limit": 100}, 1, 0),
        ("only_if", found, 2, 0),
        ("for_each", {"list": "{{ steps.n2.tasks }}"}, 3, 0),
        ("set_values", {"rows": [line]}, 4, 1),
        ("send_email", {"to": [], "subject": f"{t('subject')}: {{{{ steps.n2.count }}}}", "text": text}, 4, 0),
    ]
    return nodes, [(1, "next", 2), (2, "next", 3), (3, "next", 4), (4, "each", 5), (4, "done", 6)]


@example("tasks")
def monthly_task(t):
    first = {"every": "month", "step": 1, "time": "08:00", "day": 1, "workdays_only": True}
    title = f'{t("name")} {{{{ today | date: "MM/YYYY" }}}}'
    return _line(
        ("schedule", {"repeat": first}),
        ("task_create", {"project": "", "title": title, "due_date": "{{ today | add_days: 7 }}"}),
    )


@example("requests")
def monthly_request(t):
    first = {"every": "month", "step": 1, "time": "08:00", "day": 1, "workdays_only": True}
    title = f'{t("name")} {{{{ today | date: "MM/YYYY" }}}}'
    return _line(("schedule", {"repeat": first}), ("request_create", {"type": "", "title": title}))


@example("tasks")
def watch_address(t):
    nodes = [
        ("schedule", {"repeat": {"every": "minutes", "step": 15}}, 0, 0),
        ("http", {"url": "", "timeout": 10}, 1, 0),
        ("notify", {"to": [], "title": t("notice"), "text": "{{ steps.n2.message }}"}, 2, 1),
    ]
    return nodes, [(1, "next", 2), (2, "error", 3)]


@example("tasks")
def task_from_form(t):
    title = f'{{{{ trigger.body.title | default: "{t("name")}" }}}}'
    return _line(
        ("webhook", {"answer": t("answer")}),
        ("task_create", {"project": "", "title": title, "text": "{{ trigger.body.text }}"}),
    )


@example("tasks")
def question_in_comment(t):
    question = [{"left": "{{ trigger.comment.text }}", "op": "contains", "right": mark} for mark in ("?", "؟")]
    return _line(
        ("task_commented", {"by_people_only": True}),
        ("only_if", {"about": "values", "compare": {"any": question}}),
        ("notify", {"to": ["assignees"], "title": t("notice"), "text": "{{ trigger.comment.text | cut: 400 }}"}),
    )


@example("tasks", needs=("slack",))
def late_in_channel(t):
    text = f"{t('message')} {{{{ trigger.task.code }}}} {{{{ trigger.task.title }}}}\n{{{{ trigger.task.url }}}}"
    return _line(
        ("task_date", {"key": "target_date", "days": 1, "hour": 9}),
        ("slack_message", {"connection": "", "text": text}),
    )


@example("requests", REQUESTS, needs=("google",))
def form_into_sheet(t):
    cells = {
        "number": "{{ trigger.request.code }}",
        "subject": "{{ trigger.request.title }}",
        "sender": "{{ trigger.request.requester.name }}",
        "day": "{{ today }}",
    }
    rows = [{"column": t(name), "value": value} for name, value in cells.items()]
    return _line(
        ("request_submitted", {}),
        ("sheets_append", {"connection": "", "file": "", "sheet": "", "cells": rows}),
    )


@example("tasks", needs=("ai",))
def message_finds_project(t):
    title = f'{{{{ trigger.body.title | default: "{t("name")}" }}}}'
    task = {"project": "", "title": title, "text": "{{ trigger.body.text }}"}
    choices = [{"key": "first", "is": t("first")}, {"key": "second", "is": t("second")}]
    nodes = [
        ("webhook", {}, 0, 1),
        ("ai_choose", {"about": "{{ trigger.body.title }}\n{{ trigger.body.text }}", "choices": choices}, 1, 1),
        ("task_create", task, 2, 0),
        ("task_create", task, 2, 1),
        ("notify", {"to": [], "title": t("notice"), "text": title}, 2, 2),
    ]
    return nodes, [(1, "next", 2), (2, "first", 3), (2, "second", 4), (2, "else", 5)]


@example("requests", REQUESTS, needs=("microsoft",))
def approved_into_calendar(t):
    title = "{{ trigger.request.requester.name }}: {{ trigger.request.type.name }}"
    return _line(
        ("request_approved", {}),
        ("outlook_event", {"connection": "", "title": title, "start": "", "text": "{{ trigger.request.url }}"}),
    )


@example("tasks", needs=("teams", "ai"))
def morning_in_channel(t):
    found = {"about": "values", "compare": {"all": [{"left": "{{ steps.n2.count }}", "op": "more", "right": 0}]}}
    titles = '{{ steps.n2.tasks.title | join: "\\n" }}'
    return _line(
        ("schedule", {"repeat": {"every": "day", "step": 1, "time": "08:00", "workdays_only": True}}),
        ("task_find", {"conditions": OVERDUE, "order": "due_date", "limit": 100}),
        ("only_if", found),
        ("ai_write", {"instruction": t("wish"), "about": titles, "style": "plain"}),
        ("teams_message", {"connection": "", "text": "{{ steps.n4.text }}"}),
    )
