# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811

import json
from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from projectzero.auto import rules
from projectzero.auto import health
from projectzero.auto.models import Rule, Run
from projectzero.auto.retention import prune_runs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.permissions import PROJECT_AUTOMATION_MANAGE, PROJECT_READ
from projectzero.items.field_models import Field
from projectzero.org import changes, departments, roles
from projectzero.tests.contract.test_fields_api import define, web  # noqa: F401
from projectzero.tests.desk import caller
from projectzero.tests.give import give
from projectzero.tests.office import make_project
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

ROOT = "automation/rules/"
OPTIONS = "automation/options/"


def body(web, **changes):
    return {
        "place": web.place,
        "name": "Welcome",
        "trigger": {"kind": "created"},
        "state": "on",
        "actions": [{"kind": "comment", "text": "PRIVATE action text"}],
        "conditions": {},
        **changes,
    }


def create(web, **changes):
    res = caller(web.huda)("POST", ROOT, body(web, **changes))
    assert res.status_code == 201, res.content
    return res.json()


def test_rights_for_every_call(web):
    result = create(web)
    path = f"{ROOT}{result['id']}/"
    # Its place is no secret to a colleague of the project, the automation itself is.
    for user, status in [(web.sara, 403), (web.vera, 403), (web.omar, 404)]:
        call = caller(user)
        for method, url, data in [
            ("GET", ROOT + f"?project={web.project.id}", None),
            ("POST", ROOT, body(web)),
            ("PATCH", path, {"state": "off"}),
            ("DELETE", path, None),
            ("GET", path + "runs/", None),
            ("GET", OPTIONS + f"?project={web.project.id}", None),
        ]:
            reply = call(method, url, data)
            assert reply.status_code == (404 if url.startswith(path) else status), (method, url, reply.content)
        assert call("GET", ROOT).json() == {"results": []}
        assert call("GET", OPTIONS).json() == {"projects": [], "departments": []}
    call = caller(web.huda)
    options = call("GET", OPTIONS + f"?project={web.project.id}").json()
    assert {t["kind"] for t in options["triggers"]} == {"created", "field_changed", "status_changed", "date_reached"}
    assert {a["kind"] for a in options["actions"]} == {
        "set_field",
        "set_status",
        "assign",
        "follow",
        "comment",
        "notify",
        "create_task",
    }
    assert {p["id"] for p in options["people"]} == {str(u.id) for u in (web.huda, web.sara, web.vera)}
    assert call("GET", ROOT).json()["results"] == [result]
    assert call("GET", ROOT + f"?project={web.project.id}").json()["results"] == [result]
    assert call("GET", OPTIONS).json()["projects"] == [{"id": str(web.project.id), "name": "Website"}]
    assert call("GET", path + "runs/").json() == {"results": [], "next_cursor": None}
    assert call("PATCH", path, {"state": "paused"}).json()["stopped_because"] == "by_hand"
    assert not rules.for_place(web.place, "created").exists()
    assert call("DELETE", path).status_code == 204
    logged = list(AuditEntry.objects.filter(target_id=result["id"]).values("action", "before", "after"))
    assert {r["action"] for r in logged} == {"rule.created", "rule.changed", "rule.state_changed", "rule.deleted"}
    assert "PRIVATE" not in json.dumps(logged)


def test_nobody_saves_over_the_change_of_somebody_else(web):
    """Whoever saves a rule lends it their rights."""
    seen = create(web)
    path, call = f"{ROOT}{seen['id']}/", caller(web.huda)
    newer = call("PATCH", path, {"actions": [{"kind": "comment", "text": "Other"}], "updated_at": seen["updated_at"]})
    assert newer.status_code == 200, newer.content
    for change in ({"name": "Mine"}, {"state": "off"}, {"state": "on"}):
        refused = call("PATCH", path, {**change, "updated_at": seen["updated_at"]})
        assert (refused.status_code, refused.json()["code"]) == (409, "changed_meanwhile"), change
    # The same where a rule is switched on as a flow. Switching off is never refused.
    flow = f"automation/flows/{seen['id']}/state/"
    assert call("POST", flow, {"state": "on", "updated_at": seen["updated_at"]}).status_code == 409
    assert call("POST", flow, {"state": "on"}).status_code == 422
    off = call("POST", flow, {"state": "off"})
    assert off.status_code == 200 and off.json()["state"] == "off"
    assert call("POST", flow, {"state": "on", "updated_at": off.json()["updated_at"]}).json()["state"] == "on"
    assert Rule.objects.get().actions == [{"kind": "comment", "text": "Other"}]
    assert call("PATCH", path, {"updated_at": "soon"}).status_code == 422


def test_author_is_the_saver_and_cannot_borrow_another_users_permissions(web, workspace):
    dest = make_project(workspace, "Another", "DES")
    give(web.huda, "editor", {"project": dest.id})
    give(web.sara, "manager", {"project": web.project.id})
    give(web.sara, "reader", {"project": dest.id})
    result = create(web, actions=[{"kind": "create_task", "project_id": str(dest.id), "title": "Prepare"}])
    call = caller(web.sara)
    path = ROOT + result["id"] + "/"
    assert call("PATCH", path, {"author": str(web.huda.id)}).status_code == 422
    assert call("PATCH", path, {"name": "Mine"}).json()["details"]["code"] == "not_allowed"
    assert Rule.objects.get().author == web.huda
    Rule.objects.update(state="paused", consecutive_failures=10, stopped_because="author_gone")
    reply = call("PATCH", path, {"actions": [{"kind": "comment", "text": "Hello"}]})
    assert reply.status_code == 200, reply.content
    result = reply.json()
    assert result["author"]["id"] == str(web.sara.id)
    assert (result["state"], result["consecutive_failures"], result["stopped_because"]) == ("on", 0, None)


def test_invalid_references_and_inputs(web, workspace):
    project = make_project(workspace, "Elsewhere", "ELS")
    other = Field.objects.create(scope_type="project", project=project, type="date", name_en="Elsewhere")
    formula = Field.objects.create(scope_type="project", project=web.project, type="formula", name_en="Computed")
    number = define(web.huda, web.place, "Score", type="number")
    for action in [
        {"kind": "set_status", "state_id": str(project.states["started"].id)},
        {"kind": "follow", "user_ids": [str(web.omar.id)]},
        {"kind": "assign", "user_ids": [str(web.vera.id)], "mode": "add"},
        {"kind": "notify", "to": [{"person": str(web.omar.id)}], "text": "Hello"},
        {"kind": "set_field", "key": f"customproperty_{other.id}", "value": "2026-01-01"},
        {"kind": "set_field", "key": f"customproperty_{formula.id}", "value": 3},
        {"kind": "set_field", "key": number["key"], "value": "NaN"},
    ]:
        res = caller(web.huda)("POST", ROOT, body(web, actions=[action]))
        assert res.status_code == 422, (action, res.content)
        assert res.json()["code"] == "invalid_rule" and res.json()["details"]["path"].startswith("actions.0")
    assert not Rule.objects.exists()


def test_private_fields_do_not_escape_and_conditions_are_never_dropped(web):
    give(web.sara, [PROJECT_READ, PROJECT_AUTOMATION_MANAGE], {"project": web.project.id})
    private = define(web.huda, web.place, "PRIVATE salary", view_roles=[str(roles.builtin("manager").id)])
    cond = {"and": [{private["key"] + "__exact": "PRIVATE answer"}]}
    result = create(web, conditions=cond)
    call = caller(web.sara)
    assert call("GET", ROOT).json() == {"results": []}
    assert private["id"].encode() not in call("GET", OPTIONS + f"?project={web.project.id}").content
    assert call("GET", ROOT + result["id"] + "/runs/").status_code == 404
    res = call("POST", ROOT, body(web, conditions=cond))
    assert res.status_code == 422 and res.json()["details"]["code"] == "condition_unavailable"
    assert call("POST", ROOT, body(web, trigger={"kind": "field_changed", "key": private["key"]})).status_code == 422


def test_maximum_depth_size_and_rule_count(web):
    leaf = {"priority__exact": "low"}
    tree = leaf
    for _ in range(4):
        tree = {"and": [tree]}
    create(web, conditions=tree)
    for conditions in ({"not": tree}, {"or": [leaf] * 101}):
        assert caller(web.huda)("POST", ROOT, body(web, conditions=conditions)).status_code == 422
    Rule.objects.bulk_create(
        [
            Rule(
                project=web.project,
                author=web.huda,
                name="Other",
                trigger={"kind": "created"},
                actions=[{"kind": "comment", "text": "ok"}],
            )
            for _ in range(49)
        ]
    )
    res = caller(web.huda)("POST", ROOT, body(web))
    assert res.status_code == 409 and res.json()["code"] == "too_many_rules"


def test_run_history_uses_stable_pages_and_hides_unavailable_items(web):
    result = create(web)
    path = ROOT + result["id"] + "/runs/"
    rule = Rule.objects.get()
    item = Issue.objects.create(project=web.project, name="Visible")
    now = timezone.now()
    Run.objects.bulk_create([Run(rule=rule, issue_id=item.id, started_at=now, outcome="done") for _ in range(50)])
    gone = Run.objects.create(
        rule=rule, issue_id=uuid4(), started_at=now + timedelta(minutes=1), outcome="failed", error="target_gone"
    )
    call = caller(web.huda)
    first = call("GET", path).json()
    assert len(first["results"]) == 50
    latest = first["results"][0]
    assert latest["id"] == str(gone.id) and latest["item"] is None
    assert latest["error"]["code"] == "target_gone" and latest["error"]["message"]
    assert first["results"][1]["item"]["id"] == str(item.id)
    second = call("GET", path + "?cursor=" + first["next_cursor"]).json()
    assert second["next_cursor"] is None
    assert len({r["id"] for r in first["results"] + second["results"]}) == 51
    assert call("GET", ROOT).json()["results"][0]["last_run"]["outcome"] == "failed"
    Run.objects.update(started_at=now - timedelta(days=91))
    prune_runs({})
    assert not Run.objects.exists()


def test_department_access_without_project_triggers(web, workspace):
    with changes.change(workspace.owner) as ch:
        dept = departments.create(ch, code="OPS", name_en="Operations")
    give(web.huda, "manager", {"department": dept.id})
    query = f"?department={dept.id}"
    assert caller(web.huda)("GET", ROOT + query).json() == {"results": []}
    options = caller(web.huda)("GET", OPTIONS + query).json()
    triggers = {trigger["kind"] for trigger in options["triggers"]}
    assert "request_submitted" in triggers
    assert not {"created", "status_changed"} & triggers
    assert not {"approve", "reject", "skip", "follow"} & {action["kind"] for action in options["actions"]}
    data = body(web, place={"department": str(dept.id)})
    assert caller(web.huda)("POST", ROOT, data).status_code == 422
    assert caller(web.sara)("GET", OPTIONS + query).status_code == 404


def test_condition_ids_are_limited_to_the_source_even_for_an_owner_of_both(web, workspace):
    dest = make_project(workspace, "Another", "OTHER")
    give(web.huda, "manager", {"project": dest.id})
    call = caller(web.huda)
    for tree in (
        {"project_id": str(dest.id)},
        {"or": [{"state_id__in": [str(dest.states["started"].id)]}]},
        {"not": {"assignee_id": str(web.omar.id)}},
        {"state_group": "invented"},
    ):
        response = call("POST", ROOT, body(web, conditions=tree))
        assert response.status_code == 422, (tree, response.content)
    saved = create(
        web, conditions={"and": [{"state_group__in": ["started", "blocked"]}, {"assignee_id": str(web.sara.id)}]}
    )
    assert call("PATCH", ROOT + saved["id"] + "/", {"place": {"project": str(dest.id)}}).status_code == 422


def test_form_cannot_disclose_private_action_fields_to_another_manager(web):
    private = define(web.huda, web.place, "Private", view_roles=[str(roles.builtin("manager").id)])
    saved = create(web, actions=[{"kind": "set_field", "key": private["key"], "value": "PRIVATE"}])
    give(web.sara, [PROJECT_READ, PROJECT_AUTOMATION_MANAGE], {"project": web.project.id})
    call = caller(web.sara)
    assert call("GET", ROOT + f"?project={web.project.id}").json() == {"results": []}
    path = ROOT + saved["id"] + "/"
    for method, request in (("PATCH", {"name": "Mine"}), ("DELETE", None)):
        assert call(method, path, request).status_code == 404
    assert Rule.objects.get().author == web.huda


def test_only_managers_who_can_open_a_rule_receive_its_name(web, monkeypatch):
    private = define(web.huda, web.place, "Private", view_roles=[str(roles.builtin("manager").id)])
    saved = create(web, actions=[{"kind": "set_field", "key": private["key"], "value": "PRIVATE"}])
    give(web.sara, [PROJECT_READ, PROJECT_AUTOMATION_MANAGE], {"project": web.project.id})
    give(web.vera, "manager", {"project": web.project.id})
    recipients = set()
    monkeypatch.setattr(health.notify, "send", lambda kind, users, **kwargs: recipients.update(users))
    health.pause_for_owner(Rule.objects.get(id=saved["id"]))
    assert web.vera.id in recipients
    assert web.sara.id not in recipients
