# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone

from projectzero.auto import engine, health, registry, rules
from projectzero.auto.flow_models import FlowRun, Version
from projectzero.auto.models import Rule, Run
from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.core.permissions import PROJECT_AUTOMATION_MANAGE, PROJECT_READ
from projectzero.items import changes
from projectzero.items.management.commands.pz_formula_worker import run_tick
from projectzero.org.automation_account import ID as AUTOMATION
from projectzero.tests.give import give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]


@pytest.fixture
def grant(office):
    return give(office.sara, [PROJECT_READ, PROJECT_AUTOMATION_MANAGE], {"project": office.web.id})


@pytest.fixture
def rule(office, grant):
    return Rule.objects.create(
        author=office.sara,
        project=office.web,
        name="Acknowledge new work",
        trigger={"kind": "created"},
        actions=[{"kind": "comment", "text": "Welcome"}],
        state="on",
    )


def task(office):
    return Issue.objects.create(
        project=office.web, name="New work", state=office.web.states["unstarted"], priority="low"
    )


def attempt(rule, item, **payload):
    engine.run({"rule": str(rule.id), "issue": str(item.id), "occasion": str(uuid4()), **payload})
    return Run.objects.filter(rule=rule).latest("started_at")


def test_shared_worker_runs_only_authorized_kinds_and_replays_safely(
    office, rule, monkeypatch, django_capture_on_commit_callbacks
):
    sent = []
    monkeypatch.setattr(jobs, "_send", sent.append)
    mail = Job.objects.create(kind="core.email")
    item = task(office)
    with django_capture_on_commit_callbacks(execute=True):
        run_tick(automations=True)
    assert not sent
    assert Run.objects.get(rule=rule).outcome == "done"
    job = Job.objects.get(kind=engine.KIND, rule_id=rule.id)
    assert job.state == Job.State.DONE and "Welcome" not in str(job.payload)
    engine.run(job.payload)
    assert IssueComment.objects.filter(issue=item, actor=AUTOMATION).count() == 1
    assert Run.objects.filter(rule=rule).count() == 1
    mail.refresh_from_db()
    assert mail.state == Job.State.QUEUED


def test_skips_when_condition_misses_or_rule_changes_before_work(office, rule):
    item = task(office)
    rule.conditions = {"priority__exact": "high"}
    rule.save()
    assert attempt(rule, item).outcome == "skipped"
    rule.conditions = {"priority__exact": "low"}
    rule.save()
    assert attempt(rule, item).outcome == "done"
    version = rule.updated_at.isoformat()
    rule.name = "Edited"
    rule.save()
    assert attempt(rule, item, version=version).outcome == "skipped"
    rule.state = "off"
    rule.save()
    assert attempt(rule, item).outcome == "skipped"
    assert IssueComment.objects.filter(issue=item).count() == 1


def test_refuses_an_unreadable_condition_and_an_item_in_another_place(office, rule):
    item = task(office)
    rule.conditions = {f"customproperty_{uuid4()}__exact": "secret"}
    rule.save()
    assert attempt(rule, item).error == "condition_unavailable"
    other = Issue.objects.create(project=office.finance, name="Private")
    assert attempt(rule, other).error == "target_gone"
    assert not IssueComment.objects.exists()


def test_lost_management_grant_pauses_instead_of_using_the_triggering_person(office, rule, grant):
    item = task(office)
    take(grant)
    assert attempt(rule, item).error == "author_lost_access"
    rule.refresh_from_db()
    assert (rule.state, rule.stopped_because) == ("paused", "author_gone")
    assert not IssueComment.objects.filter(issue=item).exists()


def test_rollback_leaves_only_history_and_counts_consecutive_failures(office, rule, monkeypatch):
    item = task(office)
    rule.actions += [{"kind": "set_field", "key": "priority", "value": "urgent"}]
    rule.save()
    notes = []
    monkeypatch.setattr(health.notify, "send", lambda kind, users, **kwargs: notes.append((kind, kwargs["params"])))
    action = registry.get_action("set_field")

    def fail(*args):
        raise RuntimeError("sensitive data")

    with monkeypatch.context() as changed:
        changed.setattr(action, "run", fail)
        assert attempt(rule, item).error == "run_failed"
        assert not IssueComment.objects.filter(issue=item).exists()
        Rule.objects.filter(id=rule.id).update(consecutive_failures=8)
        assert attempt(rule, item).outcome == "failed"
    assert attempt(rule, item).outcome == "done"
    rule.refresh_from_db()
    assert rule.consecutive_failures == 0
    Rule.objects.filter(id=rule.id).update(consecutive_failures=9)
    monkeypatch.setattr(action, "run", fail)
    assert attempt(rule, item).outcome == "failed"
    assert attempt(rule, item).outcome == "skipped"
    rule.refresh_from_db()
    assert (rule.state, rule.stopped_because, rule.consecutive_failures) == ("off", "failures", 10)
    assert len(notes) == 1 and notes[0][0] == "auto.rule_stopped"
    assert notes[0][1]["reason"] and "sensitive data" not in str(notes)


def test_chain_survives_the_write_and_stops_at_ten(office, rule):
    item = task(office)
    rule.actions = [{"kind": "set_field", "key": "priority", "value": "high"}]
    rule.save()
    chain = str(uuid4())
    assert attempt(rule, item, chain=chain, depth=9).outcome == "done"
    pending = Job.objects.get(kind=changes.KIND, chain_id=chain)
    assert pending.depth == 9 and pending.rule_id == rule.id
    assert attempt(rule, item, chain=chain, depth=10).error == "chain_too_long"
    rule.refresh_from_db()
    assert rule.consecutive_failures == 0


def test_rules_and_flows_share_the_limit_of_a_chain(office, rule, monkeypatch):
    """Two rules that both answer to each new task double the work with every turn."""
    monkeypatch.setattr(engine, "MOST_IN_CHAIN", 5)
    rule.actions = [{"kind": "create_task", "project_id": str(office.web.id), "title": "Again"}]
    rule.save()
    twin = Rule.objects.create(
        author=rule.author, project=rule.project, name="Twin", trigger=rule.trigger, actions=rule.actions, state="on"
    )
    task(office)
    while run_tick(automations=True):
        pass
    done = Run.objects.filter(outcome="done")
    # Each of them began a chain with the first task, and five runs followed in it.
    assert done.count() == 2 * (1 + 5) and Issue.objects.count() == 1 + 12
    stopped = Run.objects.filter(outcome="stopped")
    assert set(stopped.values_list("rule", "error")) == {(rule.id, "chain_too_wide"), (twin.id, "chain_too_wide")}
    assert stopped.count() == 2 * 2
    rule.refresh_from_db()
    assert rule.state == "on" and rule.consecutive_failures == 0
    # A chain that a flow began counts too, and a change by a person never does.
    chain, item = uuid4(), task(office)
    flow = Version.objects.create(rule=twin, graph={"nodes": [], "edges": []}, name="", author=rule.author)
    given = {"rule": twin, "version": flow, "author": rule.author, "source": "event", "trigger_node": "n1"}
    FlowRun.objects.bulk_create(FlowRun(**given, chain_id=chain, depth=1, status="done") for _ in range(5))
    assert attempt(rule, item, chain=str(chain), depth=1).error == "chain_too_wide"
    assert attempt(rule, item, chain=str(chain), depth=0).outcome == "done"


def test_local_worker_prunes_only_expired_runs_without_dispatch(rule, monkeypatch, django_capture_on_commit_callbacks):
    expired = Run.objects.create(
        rule=rule, issue_id=uuid4(), outcome="done", started_at=timezone.now() - timedelta(days=91)
    )
    recent = Run.objects.create(rule=rule, issue_id=uuid4(), outcome="done", started_at=timezone.now())
    sent = []
    monkeypatch.setattr(jobs, "_send", sent.append)
    monkeypatch.setattr("projectzero.items.management.commands.pz_formula_worker.close_old_connections", lambda: None)
    with django_capture_on_commit_callbacks(execute=True):
        call_command("pz_formula_worker", "--once")
        assert Run.objects.filter(id=expired.id).exists()
        call_command("pz_formula_worker", "--once", "--automations")
    assert not sent
    assert list(Run.objects.filter(rule=rule)) == [recent]


def test_worker_stops_a_self_triggering_linked_task_rule(office, rule):
    rule.actions = [{"kind": "create_task", "project_id": str(office.web.id), "title": "Follow up {code}"}]
    rule.save()
    task(office)
    for _ in range(3):
        if not run_tick(automations=True):
            break
    history = Run.objects.filter(rule=rule).order_by("depth")
    assert list(history.values_list("outcome", flat=True)) == ["done"] * 10 + ["stopped"]
    assert len(set(history.values_list("chain_id", flat=True))) == 1
    assert history.last().error == "chain_too_long"
    assert not Job.objects.filter(kind=engine.KIND, depth__gte=engine.MAX_DEPTH).exists()
    assert Issue.objects.filter(project=office.web, name__startswith="Follow up ").count() == 10
    assert run_tick(automations=True) == 0


def test_parallel_branches_only_tell_the_owner_once_per_chain(office, rule, monkeypatch):
    told = []
    monkeypatch.setattr(health.notify, "send", lambda kind, users, **kwargs: told.append((kind, users)))
    chain = uuid4()
    for _ in range(2):
        item = task(office)
        assert engine.enqueue(rule, item.id, chain_id=chain, depth=10, occasion=str(item.id)) is None
    assert not Job.objects.filter(kind=engine.KIND).exists()
    assert Run.objects.filter(rule=rule, outcome="stopped", chain_id=chain).count() == 2
    assert told == [("auto.chain_stopped", [rule.author_id])]


def test_inactive_owner_is_paused_and_new_owner_can_take_over(office, rule, monkeypatch):
    give(office.lina, "manager", {"project": office.web.id})
    office.sara.is_active = False
    office.sara.save(update_fields=["is_active"])
    told = []
    monkeypatch.setattr(health.notify, "send", lambda kind, users, **kwargs: told.append((kind, users)))
    health.check_inactive_owners()
    health.pause_owned_rules(office.sara.id)
    rule.refresh_from_db()
    assert (rule.state, rule.stopped_because) == ("paused", "author_gone")
    assert told == [("auto.rule_needs_owner", [office.lina.id])]
    before = task(office)
    run_tick(automations=True)
    assert not Run.objects.filter(rule=rule).exists()
    rules.save(office.lina, {"state": "on"}, rule.id)
    after = task(office)
    run_tick(automations=True)
    assert not IssueComment.objects.filter(issue=before).exists()
    assert Run.objects.get(rule=rule, issue_id=after.id).outcome == "done"
    assert IssueComment.objects.get(issue=after).actor_id == AUTOMATION
