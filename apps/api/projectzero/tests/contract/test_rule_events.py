# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

import uuid
from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from projectzero.auto import engine, events
from projectzero.auto.models import Rule
from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.items import changes, item_values
from projectzero.items.field_models import Field
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, IssueAssignee, IssueLabel, Label

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]


def save_rule(office, trigger, *, project=None, state="on"):
    return Rule.objects.create(
        author=office.sara,
        name="Test rule",
        project=project or office.web,
        state=state,
        trigger=trigger,
        actions=[{"kind": "comment", "text": "Watched change"}],
    )


def queued(item):
    return Job.objects.get(kind=changes.KIND, state=Job.State.QUEUED, payload__issue=str(item.id))


def report(job, monkeypatch):
    monkeypatch.setattr(jobs, "current_job", lambda: job)
    events.after_item_change(changes.Change.from_payload(job.payload))


@pytest.fixture
def sent(monkeypatch):
    delivered = []
    monkeypatch.setattr(engine, "enqueue", lambda rule, item_id, **params: delivered.append((rule.pk, item_id, params)))
    return delivered


def test_created_is_routed_only_to_the_active_project_rule(office, sent, monkeypatch):
    worked = save_rule(office, {"kind": "created"})
    save_rule(office, {"kind": "created"}, project=office.finance)
    save_rule(office, {"kind": "created"}, state="off")
    save_rule(office, {"kind": "field_changed", "key": "priority"})
    item = Issue.objects.create(project=office.web, name="Created once")
    job = queued(item)
    later = save_rule(office, {"kind": "created"})
    Rule.objects.filter(pk=later.id).update(updated_at=job.created_at + timedelta(seconds=1))
    report(job, monkeypatch)
    assert sent == [
        (
            worked.pk,
            item.pk,
            {"occasion": f"change:{job.pk}", "chain_id": None, "depth": 0, "event": {"kind": "created"}},
        )
    ]


def test_native_bulk_status_transition_checks_both_sides(office, sent, monkeypatch):
    states = office.web.states
    initial, started, done = (str(states[key].id) for key in ("unstarted", "started", "completed"))
    matched = save_rule(office, {"kind": "status_changed", "from": [initial], "to": [done]})
    any_state = save_rule(office, {"kind": "status_changed", "from": None, "to": None})
    save_rule(office, {"kind": "status_changed", "from": [started], "to": [done]})
    save_rule(office, {"kind": "status_changed", "from": [initial], "to": [started]})
    item = Issue.objects.create(project=office.web, name="State changes", state_id=initial)
    queued(item).delete()
    item.state_id = done
    Issue.objects.bulk_update([item], ["state_id"])
    job = queued(item)
    report(job, monkeypatch)
    assert {rule_id for rule_id, _, _ in sent} == {matched.pk, any_state.pk}
    assert len(sent) == 2 and all(
        data["event"] == {"kind": "status_changed", "from": initial, "to": done} for _, _, data in sent
    )


def test_native_related_and_custom_field_changes_are_reported_once_per_rule(office, sent, monkeypatch):
    field = Field.objects.create(scope_type="project", project=office.web, type="number", name_en="Weight")
    item = Issue.objects.create(project=office.web, name="Watched fields")
    queued(item).delete()
    keys = {"priority", "assignees", "labels", f"customproperty_{field.id}"}
    wanted = {save_rule(office, {"kind": "field_changed", "key": key}).id: key for key in keys}
    save_rule(office, {"kind": "field_changed", "key": "start_date"})
    item.priority = "high"
    Issue.objects.bulk_update([item], ["priority"])
    IssueAssignee.objects.create(issue=item, assignee=office.lina, project=office.web)
    label = Label.objects.create(project=office.web, name="Print")
    IssueLabel.objects.create(issue=item, label=label, project=office.web)
    item_values.write(office.sara, item.id, {str(field.id): "10"})
    job = queued(item)
    report(job, monkeypatch)
    assert len(sent) == len(wanted)
    assert {rule: data["event"]["key"] for rule, _, data in sent} == wanted
    assert all(data["occasion"] == f"change:{job.pk}" for _, _, data in sent)


def test_chained_changes_and_ineligible_items(office, sent, monkeypatch):
    rule = save_rule(office, {"kind": "field_changed", "key": "priority"})
    item = Issue.objects.create(project=office.web, name="Chained event")
    queued(item).delete()
    chain_id = uuid.uuid4()
    with transaction.atomic(), changes.chain(chain_id, 4, rule.id):
        Issue.objects.filter(pk=item.id).update(priority="urgent")
    job = queued(item)
    report(job, monkeypatch)
    assert [(data["chain_id"], data["depth"]) for _, _, data in sent] == [(chain_id, 5)]
    sent.clear()
    for name in ("archived_at", "is_draft", "deleted_at"):
        Issue.all_objects.filter(pk=item.id).update(**{name: True if name == "is_draft" else timezone.now()})
        report(job, monkeypatch)
        Issue.all_objects.filter(pk=item.id).update(**{name: False if name == "is_draft" else None})
    assert not sent
