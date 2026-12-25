# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A rule of a trigger, conditions and actions as a graph, for the canvas to show. The first publishing keeps it."""

import re

from projectzero.auto import registry
from projectzero.auto.flow import steps
from projectzero.core.permissions import DEPARTMENT

TRIGGERS = {
    "task": {
        "created": "task_created",
        "status_changed": "task_status_changed",
        "field_changed": "task_field_changed",
        "date_reached": "task_date",
    },
    "request": {"field_changed": "request_field_changed", "date_reached": "request_date"},
}
ACTIONS = {
    "task": {
        "assign": "task_assign",
        "follow": "task_followers",
        "set_status": "task_status",
        "set_field": "task_update",
        "comment": "task_comment",
        "create_task": "task_create",
    },
    "request": {
        "assign": "request_assign",
        "set_status": "request_status",
        "set_field": "request_field",
        "comment": "request_note",
        "create_task": "task_create",
    },
}
STEP_WIDTH = 280
_MACRO = re.compile(r"\{\{|\{(code|title)\}")


def _word(rule):
    return "request" if DEPARTMENT in rule.place else "task"


def kinds_of(rule):
    """The steps it would have, for a small picture."""
    word = _word(rule)
    kinds = [action["kind"] for action in rule.actions]
    first = TRIGGERS[word].get(rule.trigger["kind"], rule.trigger["kind"])
    return [first, *(["only_if"] if rule.conditions else []), *(ACTIONS[word].get(kind, kind) for kind in kinds)]


def convert(rule):
    word = _word(rule)
    params = {key: value for key, value in rule.trigger.items() if key != "kind" and value is not None}
    if word == "request" and "to" in params:
        params["to"] = registry.requests.standards(params["to"])
    settings = [params, *([{"about": word, "conditions": rule.conditions}] if rule.conditions else [])]
    settings += [_settings(action, word) for action in rule.actions]
    found = list(zip(kinds_of(rule), settings, strict=True))
    nodes = [
        {
            "id": f"n{number}",
            "kind": kind,
            "name": "",
            "x": (number - 1) * STEP_WIDTH,
            "y": 0,
            "params": params,
            "on_error": "stop",
            "retry": {"times": 0, "seconds": 60},
            "off": False,
            "note": "",
        }
        for number, (kind, params) in enumerate(found, 1)
    ]
    edges = [{"from": a["id"], "port": steps.NEXT, "to": b["id"]} for a, b in zip(nodes, nodes[1:])]
    return {"nodes": nodes, "edges": edges}


def _settings(action, word):
    about_request = word == "request"
    people = [{"person": str(id)} for id in action.get("user_ids", [])]
    match action["kind"]:
        case "assign" if not about_request:
            return {"mode": action["mode"], "people": people}
        case "assign" | "follow":
            return {"people": people}
        case "set_status" if about_request:
            return {"status": next(iter(registry.requests.standards([action["state_id"]])), None)}
        case "set_status":
            return {"status": str(action["state_id"])}
        case "set_field":
            return {"changes": [{"key": action["key"], "value": _literal(action["value"])}]}
        case "comment":
            return {"text": _literal(action["text"])}
        case "notify":
            return {"to": action["to"], "text": _literal(action["text"])}
    title, text = action["title"], action.get("description", "")
    if about_request and "{code}" not in title and "{code}" not in text:
        text = f"{text}\n{{code}}".strip()
    made = {"project": str(action["project_id"]), "title": _macros(title, word), "text": _macros(text, word)}
    return made if about_request else {**made, "link": "{{ trigger.task.id }}"}


def _literal(value):
    """Two braces that somebody typed stay two braces."""
    return value.replace("{{", '{{ "{{" }}') if isinstance(value, str) else value


def _macros(text, word):
    return _MACRO.sub(lambda found: f"{{{{ trigger.{word}.{found[1]} }}}}" if found[1] else _literal("{{"), text)
