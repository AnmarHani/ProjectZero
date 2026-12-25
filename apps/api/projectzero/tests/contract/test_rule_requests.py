# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

from datetime import date

import pytest
from freezegun import freeze_time

from projectzero.auto import dates
from projectzero.auto.models import Rule, Run
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPT_SETTINGS_MANAGE
from projectzero.items import values
from projectzero.items.field_models import Field
from projectzero.items.management.commands.pz_formula_worker import run_tick
from projectzero.org import changes, departments
from projectzero.org.automation_account import ID as AUTOMATION
from projectzero.req import queues, service
from projectzero.req.content import assignee
from projectzero.req.models import Status
from projectzero.req.service import decide, lifecycle
from projectzero.tests.desk import (
    again,
    asked,
    both,
    caller,
    desk,  # noqa: F401
    field_ids,
    person,
    publish,
    send,
    staff,  # noqa: F401
    step,
    with_steps,
    write,
)
from projectzero.tests.give import give, take
from plane.db.models import IssueActivity, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

RULES = "automation/rules/"
NOTE = {"kind": "comment", "text": "Purchased from the catalog"}
Standard = Status.Standard


def rule_body(department, trigger, actions=None, **overrides):
    return {
        "place": {"department": str(department.id)},
        "name": "Laptop routing",
        "trigger": trigger,
        "actions": [NOTE] if actions is None else actions,
        "state": "on",
        **overrides,
    }


def save_rule(desk, trigger, actions=None, *, author=None, **overrides):
    response = caller(author or desk.mona)("POST", RULES, rule_body(desk.it, trigger, actions, **overrides))
    assert response.status_code == 201, response.content
    return Rule.objects.get(pk=response.json()["id"])


def drain():
    for _ in range(8):
        if run_tick(automations=True) == 0:
            return
    pytest.fail("The local automation worker did not drain")


def matched_rules(desk, trigger, request_type, other_type, actions=None):
    exact = save_rule(desk, {**trigger, "type": str(request_type.id)}, actions)
    any_type = save_rule(desk, trigger, actions)
    different = save_rule(desk, {**trigger, "type": str(other_type.id)}, actions)
    return exact, any_type, different


def assert_matched(request, rules):
    exact, any_type, different = rules
    actual = Run.objects.filter(rule__in=rules)
    assert set(actual.values_list("rule_id", "issue_id", "outcome")) == {
        (exact.id, request.pk, "done"),
        (any_type.id, request.pk, "done"),
    }
    assert actual.count() == 2
    assert not different.runs.exists()


def approval_type(desk, staff):
    return publish(
        desk.mona,
        desk.it,
        name=both("Buy equipment"),
        form=with_steps(step("First", person(staff["Huda"])), step("Last", person(staff["Adam"]))),
        resolvers=[person(desk.omar)],
    )


def test_submission_ignores_drafts_and_other_departments(desk, workspace):
    other_type = publish(desk.mona, desk.it, name=both("Order a phone"))
    with changes.change(workspace.owner) as change:
        another = departments.create(change, code="OPS", name_en="Operations")
    give(desk.mona, "manager", {"department": another.id})
    elsewhere = publish(desk.mona, another)
    rules = matched_rules(desk, {"kind": "request_submitted"}, desk.laptop, other_type)

    draft = write(desk.sara, desk.laptop)
    send(desk.sara, elsewhere)
    drain()
    assert not Run.objects.exists()

    request = service.submit(desk.sara, draft.pk, key="submit-laptop")
    service.submit(desk.sara, draft.pk, key="submit-laptop")
    drain()
    assert_matched(request, rules)
    assert IssueComment.objects.filter(issue_id=request.pk, actor=AUTOMATION).count() == 2


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_approval_trigger_is_emitted_only_for_the_chain_outcome(desk, staff, decision):
    request_type = approval_type(desk, staff)
    kinds = {"approve": "request_approved", "reject": "request_rejected"}
    rules = matched_rules(desk, {"kind": kinds[decision]}, request_type, desk.laptop)
    request = send(desk.sara, request_type)
    send(desk.sara, desk.laptop)
    drain()
    assert not Run.objects.exists()

    decide.decide(staff["Huda"], asked(staff["Huda"], request).id, "approve")
    drain()
    assert not Run.objects.exists()

    decide.decide(staff["Adam"], asked(staff["Adam"], request, number=2).id, decision, "Purchasing review")
    drain()
    assert_matched(request, rules)


@pytest.mark.parametrize(
    ("trigger", "standard"),
    [
        ("request_status_changed", Standard.WAITING_FOR_REQUESTER),
        ("request_resolved", Standard.RESOLVED),
        ("request_reopened", Standard.OPEN),
    ],
)
def test_working_lifecycle_triggers(desk, trigger, standard):
    other_type = publish(desk.mona, desk.it, name=both("Order a phone"))
    request = send(desk.sara, desk.laptop)
    if trigger == "request_reopened":
        lifecycle.resolve(desk.mona, request.pk)
    config = {"kind": trigger}
    if trigger == "request_status_changed":
        config["to"] = [str(queues.status(desk.it.id, standard).id)]
        different_status = [str(queues.status(desk.it.id, Standard.IN_PROGRESS).id)]
        save_rule(desk, {**config, "to": different_status})
    rules = matched_rules(desk, config, desk.laptop, other_type)

    if trigger == "request_reopened":
        lifecycle.reopen(desk.sara, request.pk)
    else:
        lifecycle.transition(desk.mona, request.pk, standard)
    drain()
    assert again(request).status.standard == standard
    assert_matched(request, rules)
    assert Run.objects.count() == 2


@pytest.mark.parametrize("mode", ["replace", "add"])
def test_rule_actions_use_request_services_and_attribute_activity(desk, mode):
    field = Field.objects.create(scope_type="department", department=desk.it, type="number", name_en="Approved spend")
    rule = save_rule(
        desk,
        {"kind": "request_submitted"},
        [
            {"kind": "assign", "mode": mode, "user_ids": [str(desk.omar.id)]},
            {"kind": "set_status", "state_id": str(queues.status(desk.it.id, Standard.WAITING_FOR_REQUESTER).id)},
            {"kind": "set_field", "key": "priority", "value": "high"},
            {"kind": "set_field", "key": f"customproperty_{field.id}", "value": "42"},
            NOTE,
        ],
    )
    request = send(desk.sara, desk.laptop)
    drain()

    assert rule.runs.get().outcome == "done"
    request = again(request)
    assert request.status.standard == Standard.WAITING_FOR_REQUESTER
    assert assignee.of(request) == desk.omar
    assert request.issue.priority == "high"
    assert values.read([request.pk])[request.pk][str(field.id)] == "42"
    comments = caller(desk.mona)("GET", f"requests/{request.pk}/comments/")
    assert comments.status_code == 200
    [note] = comments.json()["results"]
    assert (note["actor"], note["comment_stripped"]) == (str(AUTOMATION), NOTE["text"])
    assert note["pz"]["private"] is True
    assert {"status", "priority", f"customproperty_{field.id}"} <= set(
        IssueActivity.objects.filter(issue_id=request.pk, actor=AUTOMATION).values_list("field", flat=True)
    )


def test_field_change_filters_by_key_and_rules_evaluate_conditions(desk):
    other_type = publish(desk.mona, desk.it, name=both("Order a phone"))
    request = send(desk.sara, desk.laptop)
    drain()
    trigger = {"kind": "field_changed", "key": "priority"}
    rules = matched_rules(desk, trigger, desk.laptop, other_type)
    other_key = save_rule(desk, {**trigger, "key": "target_date"})
    condition = save_rule(desk, trigger, conditions={"priority__exact": "urgent"})

    lifecycle.set_priority(desk.mona, request.pk, "high")
    lifecycle.set_priority(desk.mona, request.pk, "high")
    drain()

    assert_matched(request, rules)
    assert not other_key.runs.exists()
    assert condition.runs.get().outcome == "skipped"


def test_automation_custom_field_change_reaches_a_second_rule(desk):
    field = Field.objects.create(scope_type="department", department=desk.it, type="number", name_en="Approved spend")
    key = f"customproperty_{field.id}"
    first = save_rule(desk, {"kind": "request_submitted"}, [{"kind": "set_field", "key": key, "value": "42"}])
    second = save_rule(
        desk,
        {"kind": "field_changed", "key": key, "type": str(desk.laptop.id)},
        conditions={f"{key}__exact": "42"},
    )
    request = send(desk.sara, desk.laptop)
    drain()

    origin, chained = (rule.runs.get() for rule in (first, second))
    assert (origin.outcome, chained.outcome, chained.depth) == ("done", "done", 1)
    assert origin.chain_id == chained.chain_id
    assert IssueComment.objects.filter(issue_id=request.pk, actor=AUTOMATION).count() == 1


@freeze_time("2027-01-31 21:10:00")
def test_date_reached_uses_local_day_and_runs_once_for_matching_requests(desk):
    settings = OrgSettings.get()
    settings.timezone = "Asia/Riyadh"
    settings.save(update_fields=["timezone"])
    other_type = publish(desk.mona, desk.it, name=both("Order a phone"))
    due = date(2027, 2, 1).isoformat()
    request = send(desk.sara, desk.laptop, date=due)
    send(desk.sara, desk.laptop, date="2027-02-02")
    write(desk.sara, desk.laptop, date=due)
    config = {"kind": "date_reached", "key": f"customproperty_{field_ids(desk.laptop)['date']}", "days": 0, "hour": 0}
    rules = matched_rules(desk, config, desk.laptop, other_type)

    dates.schedule()
    drain()
    with freeze_time("2027-01-31 22:10:00"):
        dates.schedule()
        drain()
    assert_matched(request, rules)


def test_revoking_settings_management_stops_run_as_author(desk):
    grant = give(desk.omar, [DEPT_SETTINGS_MANAGE], {"department": desk.it.id})
    rule = save_rule(desk, {"kind": "request_submitted"}, author=desk.omar)
    request = send(desk.sara, desk.laptop)
    take(grant)
    drain()

    run = rule.runs.get()
    assert (run.issue_id, run.outcome, run.error) == (request.pk, "failed", "author_lost_access")
    assert not IssueComment.objects.filter(issue_id=request.pk).exists()


def test_status_change_chain_stops_after_ten_actions(desk):
    progress = str(queues.status(desk.it.id, Standard.IN_PROGRESS).id)
    waiting = str(queues.status(desk.it.id, Standard.WAITING_FOR_REQUESTER).id)
    outbound = save_rule(
        desk, {"kind": "request_status_changed", "to": [progress]}, [{"kind": "set_status", "state_id": waiting}]
    )
    inbound = save_rule(
        desk, {"kind": "request_status_changed", "to": [waiting]}, [{"kind": "set_status", "state_id": progress}]
    )
    request = send(desk.sara, desk.laptop)
    lifecycle.transition(desk.mona, request.pk, Standard.IN_PROGRESS)
    drain()

    history = list(Run.objects.filter(rule__in=(outbound, inbound)).order_by("depth"))
    assert [run.depth for run in history] == list(range(11))
    assert [run.outcome for run in history] == ["done"] * 10 + ["stopped"]
    assert {run.issue_id for run in history} == {request.pk}
    assert len({run.chain_id for run in history}) == 1
    assert history[-1].error == "chain_too_long"
    assert again(request).status.standard == Standard.IN_PROGRESS
