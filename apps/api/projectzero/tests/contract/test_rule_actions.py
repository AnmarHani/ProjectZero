# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

import pytest
from crum import impersonate
from django.db import transaction

from projectzero.auto import actions, registry
from projectzero.auto.models import Rule
from projectzero.core.audit_models import AuditEntry
from projectzero.core.notify_models import NotifyPref
from projectzero.items import values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import roles
from projectzero.tests.give import give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import (
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueComment,
    IssueRelation,
    IssueSubscriber,
    Notification,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]


@pytest.fixture
def rule(office):
    return Rule.objects.create(
        project=office.web, author=office.sara, name="Ready <next>", trigger={"kind": "created"}, actions=[]
    )


@pytest.fixture
def issue(office):
    with impersonate(office.lina):
        return Issue.objects.create(project=office.web, name="Check boxes", start_date="2026-12-20")


def perform(rule, issue, kind, **params):
    with transaction.atomic():
        return registry.get_action(kind).run(rule, issue, params)


def test_status_fields_assignments_and_follow_use_plane_records(office, rule, issue):
    perform(rule, issue, "set_status", state_id=str(office.web.states["completed"].id))
    perform(rule, issue, "set_field", key="priority", value="high")
    perform(rule, issue, "set_field", key="target_date", value="2026-12-21")
    perform(rule, issue, "assign", user_ids=[str(office.lina.id)], mode="replace")
    perform(rule, issue, "assign", user_ids=[str(office.adam.id)], mode="add")
    perform(rule, issue, "assign", user_ids=[str(office.adam.id)], mode="replace")
    perform(rule, issue, "follow", user_ids=[str(office.vera.id)])
    perform(rule, issue, "follow", user_ids=[str(office.vera.id)])
    issue.refresh_from_db()
    assert issue.state_id == office.web.states["completed"].id and issue.completed_at
    assert issue.priority == "high" and str(issue.target_date) == "2026-12-21"
    assert issue.updated_by_id == office.sara.id
    assert list(IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True)) == [office.adam.id]
    assert IssueSubscriber.objects.filter(issue=issue, subscriber=office.vera).count() == 1
    assert {"state", "priority", "target_date", "assignees"} <= set(
        IssueActivity.objects.filter(issue=issue, actor=office.sara).values_list("field", flat=True)
    )
    followed = AuditEntry.objects.filter(rule_id=rule.id, action="item.automated", after={"kind": "follow"})
    assert followed.count() == 1


def test_comment_is_escaped_and_attributed_to_the_author_and_rule(office, rule, issue):
    perform(rule, issue, "comment", text="<script>unsafe</script>\nCheck the boxes")
    comment = IssueComment.objects.get(issue=issue)
    assert comment.actor_id == office.sara.id
    assert "&lt;script&gt;unsafe&lt;/script&gt;" in comment.comment_html
    assert "(written by the automation “Ready &lt;next&gt;”)" in comment.comment_html
    assert IssueActivity.objects.filter(issue=issue, actor=office.sara, issue_comment=comment).exists()
    log = AuditEntry.objects.get(rule_id=rule.id, action="item.automated", target_id=issue.id)
    assert log.actor_id == office.sara.id and log.after == {"kind": "comment"}


def test_notify_uses_the_normal_inbox_and_drops_the_closed_item_recipient(office, rule, issue, make_user, monkeypatch):
    closed = make_user("former-creator@example.org")
    for user in (office.adam, closed):
        NotifyPref.objects.create(user=user, kind=actions.NOTICE, email=False)
    monkeypatch.setattr(actions.notify.mail, "send", lambda *args, **kw: pytest.fail("No mail in this test"))
    removed = give(closed, "editor", {"project": office.web.id})
    Issue.objects.filter(pk=issue.id).update(created_by_id=closed.id)
    take(removed)
    perform(rule, issue, "notify", to=["creator", {"person": str(office.adam.id)}], text="Boxes are ready")
    [notice] = Notification.objects.filter(entity_identifier=issue.id, entity_name="pz")
    assert notice.receiver_id == office.adam.id and notice.data["pz"]["text"] == "Boxes are ready"
    assert notice.data["pz"]["kind"] == actions.NOTICE


def test_create_linked_task_and_refuse_a_destination_after_access_is_lost(office, rule, issue):
    grant = give(office.sara, "editor", {"project": office.finance.id})
    params = {"project_id": str(office.finance.id), "title": "Ship {code}", "description": "{title} for {owner}"}
    task = perform(rule, issue, "create_task", **params)
    assert task.project_id == office.finance.id and task.created_by_id == office.sara.id
    assert task.name == f"Ship WEB-{issue.sequence_id}" and task.description_html == "<p>Check boxes for {owner}</p>"
    assert IssueRelation.objects.filter(issue=issue, related_issue=task, relation_type="relates_to").exists()
    take(grant)
    with pytest.raises(registry.Bad, match="not_allowed"):
        perform(rule, issue, "create_task", **params)
    assert Issue.objects.filter(project=office.finance).count() == 1


def test_source_scope_and_restricted_field_refuse_and_roll_back(office, rule, issue):
    field = Field.objects.create(scope_type="project", project=office.web, type="number", name_en="Estimate")
    perform(rule, issue, "set_field", key=f"customproperty_{field.id}", value="10")
    assert values.read([issue.id])[issue.id] == {str(field.id): "10"}
    FieldRole.objects.create(field=field, role=roles.builtin("manager"), can_view=True, can_edit=True)
    with pytest.raises(registry.Bad, match="not_allowed"), transaction.atomic():
        perform(rule, issue, "set_field", key="priority", value="high")
        perform(rule, issue, "set_field", key=f"customproperty_{field.id}", value="20")
    assert values.read([issue.id])[issue.id] == {str(field.id): "10"}
    issue.refresh_from_db()
    assert issue.priority != "high"
    assert AuditEntry.objects.filter(rule_id=rule.id, action="item.automated").count() == 1
    other = Issue.objects.create(project=office.finance, name="Private item")
    with pytest.raises(registry.Bad, match="target_gone"):
        perform(rule, other, "comment", text="Wrong project")
    assert not IssueComment.objects.filter(issue=other).exists()
