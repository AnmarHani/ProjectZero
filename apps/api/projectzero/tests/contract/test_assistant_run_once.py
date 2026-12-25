# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

"""A lost response, a retry in a second tab and an interrupted plan all use the same per-step ledger."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections
from django.test import Client

from projectzero.ai.assistant import run as running
from projectzero.ai.run_models import Run, RunStep
from projectzero.core.audit_models import AuditEntry
from projectzero.tests.contract.test_assistant_run import LATEST, URL, ai_on, confirm, new_item, plan, signed, states  # noqa: F401
from projectzero.tests.office import office  # noqa: F401
from plane.bgtasks.issue_activities_task import issue_activity
from plane.celery import app
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.feature("assistant")]


@pytest.mark.django_db(transaction=True)
def test_two_tabs_confirm_the_same_steps_and_retry_after_losing_the_answer(office, plan, monkeypatch):
    user, project = office.sara, office.web
    steps = signed(
        user,
        plan,
        *(
            new_item(project, f"Private title {n}", state_id=str(state.id))
            for n, state in enumerate(project.states.values())
        ),
    )
    del steps[2]
    sent = []

    def record(name, args=None, kwargs=None, **options):
        if name == issue_activity.name:
            sent.append(kwargs)

    monkeypatch.setattr(app, "send_task", record)
    # Both requests reach the first insert. The unique (run, n) row decides who writes this step.
    first = threading.Barrier(2, timeout=15)
    get_or_create = RunStep.objects.get_or_create

    def together(**kwargs):
        if kwargs["n"] == 1:
            first.wait()
        return get_or_create(**kwargs)

    def post(browser):
        try:
            response = browser.post(URL, json.dumps({"steps": steps}), content_type="application/json")
            assert response.status_code == 200, response.content
            return response.json()
        finally:
            connections.close_all()

    browsers = [Client(), Client()]
    for browser in browsers:
        browser.force_login(user)
    with monkeypatch.context() as patch, ThreadPoolExecutor(max_workers=2) as pool:
        patch.setattr(RunStep.objects, "get_or_create", together)
        one, two = pool.map(post, browsers)

    assert one == two == confirm(user, steps).json()
    assert [(row["n"], row["state"]) for row in one["results"]] == [(n, "done") for n in (1, 2, 4, 5)]
    assert Run.objects.count() == 1 and RunStep.objects.count() == 4
    items = Issue.objects.filter(project=project).order_by("sequence_id")
    assert list(items.values_list("state__group", flat=True)) == ["backlog", "unstarted", "completed", "cancelled"]
    ids = {str(item.id) for item in items}
    assert len(sent) == 4 and {task["issue_id"] for task in sent if task["notification"]} == ids
    entries = AuditEntry.objects.filter(action=running.CHANGED_WITH_AI, actor_id=user.id, ai_assisted=True)
    assert entries.count() == 4 and {entry.target_id for entry in entries} == ids
    assert all(entry.after == {"keys": ["state_id", "title"]} and entry.before is None for entry in entries)


@pytest.mark.django_db
def test_recovery_after_interruption_includes_only_committed_steps(office, plan, monkeypatch):
    user, project = office.sara, office.web
    steps = signed(user, plan, new_item(project, "First"), new_item(project, "Second"))
    original = running._step

    def interrupt(request, held, n, *args):
        if n == 2:
            raise RuntimeError("Interrupted before the next step")
        return original(request, held, n, *args)

    with monkeypatch.context() as patch:
        patch.setattr(running, "_step", interrupt)
        with pytest.raises(RuntimeError, match="Interrupted"):
            confirm(user, steps)
    browser = Client()
    browser.force_login(user)
    latest = browser.get(LATEST).json()
    assert latest["id"] == str(plan) and [row["n"] for row in latest["results"]] == [1]
    assert Issue.objects.get().name == "First"
    steps[0]["fields"] = {"title": "A late correction"}
    assert states(confirm(user, steps)) == [(1, "done", None), (2, "done", None)]
    assert list(Issue.objects.order_by("sequence_id").values_list("name", flat=True)) == ["First", "Second"]
