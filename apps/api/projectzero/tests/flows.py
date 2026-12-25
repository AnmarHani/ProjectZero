# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Flows for tests, written short: `flow(sara, web, node("n1", "task_created"), node("n2", "stop"))`."""

import pytest
from crum import impersonate
from freezegun import freeze_time

from projectzero.auto.flow import flows
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule
from projectzero.items.management.commands.pz_formula_worker import run_tick
from plane.db.models import Issue, Project

ROOT = "automation/flows/"


def node(id, kind, *, on_error="stop", retry=None, off=False, name="", **params):
    return {
        "id": id,
        "kind": kind,
        "name": name,
        "x": int(id[1:]) * 100,
        "y": 0,
        "params": params,
        "on_error": on_error,
        "retry": {"times": 0, "seconds": 60, **(retry or {})},
        "off": off,
        "note": "",
    }


def graph(*nodes, lines=None):
    """Without `lines` every step follows the one before. With them: `"n1 n2, n2:yes n3"`."""
    if lines is None:
        found = [(one["id"], "next", two["id"]) for one, two in zip(nodes, nodes[1:])]
    else:
        found = []
        for line in filter(None, map(str.strip, lines.split(","))):
            start, end = line.split()
            id, _, port = start.partition(":")
            found.append((id, port or "next", end))
    return {"nodes": list(nodes), "edges": [{"from": a, "port": port, "to": b} for a, port, b in found]}


def draft(user, place, *nodes, lines=None, **more):
    """`place` is a project, a department or None for the organization."""
    place = place and {"project" if isinstance(place, Project) else "department": str(place.id)}
    made = flows.create(user, {"place": place, "name": "Test", "graph": graph(*nodes, lines=lines), **more})
    return Rule.objects.get(id=made["id"])


def flow(user, place, *nodes, lines=None, **more):
    """A published flow that is on."""
    rule = draft(user, place, *nodes, lines=lines, **more)
    flows.publish(user, rule.id, seen(rule))
    rule.refresh_from_db()
    return rule


def seen(rule, **more):
    """What somebody sends who has the draft in front of them as it is now."""
    return {"updated_at": flows.changed_at(Rule.objects.get(id=rule.id)).isoformat(), **more}


def settle():
    """Do all the work that is due."""
    for _ in range(200):
        if not run_tick(automations=True):
            return
    raise AssertionError("The queue never ends")


def start(rule, user=None, **input):
    """Start it by hand and let it go as far as it can. The run as it is then."""
    run = flows.start(user or rule.author, rule.id, {"input": input})
    settle()
    return FlowRun.objects.get(id=run.id)


def try_out(user, rule, **given):
    run = flows.test(user, rule.id, seen(rule, **given))
    settle()
    return FlowRun.objects.get(id=run.id)


def done(run):
    """What it did, in order: `[("n2", "", "done", "next"), …]`."""
    rows = run.steps.order_by("started_at", "created_at", "id")
    return [(row.node, row.path, row.status, row.port) for row in rows]


def output(run, node, path=""):
    return run.steps.filter(node=node, path=path).order_by("-attempt").first().output


def make_task(project, title="Task", *, by=None, state="unstarted", **columns):
    with impersonate(by):
        return Issue.objects.create(project=project, name=title, state=project.states[state], **columns)


@pytest.fixture
def clock():
    """Time stands still on a Sunday, until the test moves it."""
    with freeze_time("2030-01-06 08:00:00") as frozen:
        yield frozen
