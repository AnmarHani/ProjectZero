# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Only explicitly registered triggers and actions can be saved or run."""

from dataclasses import dataclass
from typing import Callable

from projectzero.core import i18n
from projectzero.core.permissions import DEPARTMENT, PROJECT


class Bad(ValueError):
    def __init__(self, code, path=""):
        super().__init__(code)
        self.code = code
        self.path = path


@dataclass
class Kind:
    places: frozenset
    check: Callable
    run: Callable | None = None


TRIGGERS = {}
ACTIONS = {}
_RUNNERS = {}
_REQUEST_TRIGGERS = {}
_REQUEST_ACTIONS = {}
requests = None


def register_requests(adapter):
    global requests
    if requests is not None:
        raise ValueError("Request automation already registered")
    requests = adapter


def _catalogue(place):
    if place and DEPARTMENT in place:
        return _REQUEST_TRIGGERS, _REQUEST_ACTIONS
    return TRIGGERS, ACTIONS


def check_name(kind):
    if kind.lower().startswith(("approve", "reject", "skip")):
        raise ValueError("Automation cannot decide approval steps")


def register_trigger(kind, places, check):
    check_name(kind)
    triggers, _ = _catalogue(places)
    if kind in triggers:
        raise ValueError(kind)
    triggers[kind] = Kind(frozenset(places), check)


def register_action(kind, places, check, run=None):
    check_name(kind)
    _, actions = _catalogue(places)
    runner = _RUNNERS.get(kind) if PROJECT in places else None
    if kind in actions or (run and runner):
        raise ValueError(kind)
    actions[kind] = Kind(frozenset(places), check, run or runner)


def runs(kind):
    """The app imports actions.py before kinds.py. Accept either registration order."""
    check_name(kind)

    def bind(fn):
        if kind in _RUNNERS or (kind in ACTIONS and ACTIONS[kind].run):
            raise ValueError(kind)
        _RUNNERS[kind] = fn
        if kind in ACTIONS:
            ACTIONS[kind].run = fn
        return fn

    return bind


def get_action(kind, place=None):
    return _catalogue(place)[1].get(kind)


def get_trigger(kind, place=None):
    return _catalogue(place)[0].get(kind)


def options(place, locale=None):
    scope = next(iter(place))
    triggers, actions = _catalogue(place)

    def choices(group, items):
        result = []
        for key, spec in items.items():
            if scope not in spec.places:
                continue
            name = "private_note" if scope == DEPARTMENT and group == "action" and key == "comment" else key
            result.append({"kind": key, "label": i18n.t(f"automation.{group}.{name}", locale), "params": {}})
        return result

    return {"triggers": choices("trigger", triggers), "actions": choices("action", actions)}
