# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""The addresses of flows: who may call them, what they answer, and that a run belongs to its author."""

import json
from uuid import uuid4

import pytest

from projectzero.auto.flow import connections, examples, flows, run, steps
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule
from projectzero.core import i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.items.field_models import Field
from projectzero.tests.desk import caller, desk, refusal  # noqa: F401
from projectzero.tests.flows import ROOT, draft, flow, graph, make_task, node, seen, settle, start
from projectzero.tests.give import ORG, give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
START = node("n1", "manual")
SECRET = "PRIVATE words"


@pytest.fixture
def sara(office):
    office.sara.grant = give(office.sara, MANAGE, {"project": office.web.id})
    return office.sara


@pytest.fixture
def lina(office):
    give(office.lina, MANAGE, {"project": office.web.id})
    return office.lina


def value(id, text):
    return node(id, "set_values", rows=[{"name": "v", "value": text}])


def test_from_a_draft_to_a_run(office, sara):
    call = caller(sara)
    made = call("POST", ROOT, {"place": {"project": str(office.web.id)}, "name": " Hello "})
    assert made.status_code == 201
    made = made.json()
    assert (made["name"], made["state"], made["classic"], made["published"]) == ("Hello", "off", False, None)
    assert [each["code"] for each in made["problems"]] == ["no_trigger"] and made["can_edit"] and made["changed"]
    path = f"{ROOT}{made['id']}/"
    assert refusal(call("POST", path + "state/", {"state": "on"})) == (409, "not_published")
    refused = call("POST", path + "publish/", {"state": "on", "updated_at": made["updated_at"]})
    assert refusal(refused) == (400, "has_problems")
    assert refused.json()["details"]["problems"][0]["code"] == "no_trigger"

    nodes = graph(START, value("n2", "a"))
    saved = call("PATCH", path, {"graph": nodes, "updated_at": made["updated_at"]})
    assert saved.status_code == 200 and saved.json()["problems"] == [] and saved.json()["graph"] == nodes
    assert refusal(call("PATCH", path, {"name": "x", "updated_at": made["updated_at"]})) == (409, "changed_meanwhile")
    assert refusal(call("POST", path + "run/", {})) == (409, "not_by_hand")

    on = call("POST", path + "publish/", {"state": "on", "updated_at": saved.json()["updated_at"]}).json()
    assert (on["state"], on["published"]["number"], on["changed"]) == ("on", 1, False)
    run = call("POST", path + "run/", {"input": {}})
    assert run.status_code == 201 and run.json()["status"] == "waiting"
    settle()
    [listed] = call("GET", path + "runs/").json()["results"]
    assert (listed["id"], listed["status"], listed["source"], listed["version"]) == (
        run.json()["id"],
        "done",
        "manual",
        1,
    )
    whole = call("GET", f"automation/runs/{listed['id']}/").json()
    assert not whole["private"] and [step["node"] for step in whole["steps"]] == ["n1", "n2"]
    assert whole["steps"][1]["output"] == {"v": "a"} and whole["graph"] == nodes

    [row] = call("GET", "automation/rules/").json()["results"]
    assert (row["flow"], row["steps"], row["problems"], row["last_run"]["outcome"]) == (
        True, ["manual", "set_values"], 0, "done",
    )  # fmt: skip
    assert call("GET", path).json() == {**on, "updated_at": on["updated_at"]}
    logged = AuditEntry.objects.filter(target_id=made["id"]).values_list("action", flat=True)
    assert set(logged) == {"rule.created", "rule.changed", "rule.state_changed"}
    assert call("DELETE", path).status_code == 204 and call("GET", path).status_code == 404


def test_drafts_and_versions(office, sara):
    call, rule = caller(sara), flow(sara, office.web, START, value("n2", "one"))
    path = f"{ROOT}{rule.id}/"
    shown = call("GET", path).json()
    shown["graph"]["nodes"][1]["params"]["rows"][0]["value"] = "two"
    saved = call("PATCH", path, {"graph": shown["graph"], "updated_at": shown["updated_at"]}).json()
    assert saved["changed"]
    # The draft is not live yet.
    assert start(rule).steps.get().output == {"v": "one"}
    call("POST", path + "publish/", {"state": "on", "updated_at": saved["updated_at"]})
    assert start(Rule.objects.get()).steps.get().output == {"v": "two"}
    listed = call("GET", path + "versions/").json()["results"]
    assert [(row["number"], row["live"], row["by"]["display_name"]) for row in listed] == [
        (2, True, "Sara"), (1, False, "Sara"),
    ]  # fmt: skip
    back = call("POST", path + "versions/1/restore/", seen(rule)).json()
    assert back["changed"] and back["graph"]["nodes"][1]["params"]["rows"][0]["value"] == "one"
    assert call("POST", path + "versions/9/restore/", seen(rule)).status_code == 404


def test_nobody_runs_a_draft_that_they_have_not_seen(office, sara, lina):
    """Lina adds a step while Sara has the flow open. It would run with the rights of Sara."""
    rule = flow(sara, office.web, START, value("n2", "one"))
    call, path, opened = caller(sara), f"{ROOT}{rule.id}/", seen(rule)
    spy = node("n3", "send_email", to=["lina@office.example.com"], subject="All", text="{{ trigger | json }}")
    flows.save(lina, rule.id, seen(rule, graph=graph(START, value("n2", "one"), spy)))
    for end in ("publish/", "test/", "versions/1/restore/"):
        assert refusal(call("POST", path + end, opened)) == (409, "changed_meanwhile"), end
        for wrong in ({}, {"updated_at": None}, {"updated_at": "soon"}):
            assert call("POST", path + end, wrong).status_code == 422, end
    rule.refresh_from_db()
    assert (rule.live.number, rule.author, len(rule.graph["nodes"])) == (1, sara, 3) and not FlowRun.objects.exists()
    assert call("POST", path + "test/", seen(rule)).status_code == 201
    assert call("POST", path + "publish/", seen(rule)).json()["published"]["number"] == 2


ADDRESSES = [
    ("GET", "", None),
    ("PATCH", "", {"name": "x", "updated_at": "2030-01-01"}),
    ("POST", "publish/", {"state": "on"}),
    ("POST", "state/", {"state": "off"}),
    ("GET", "versions/", None),
    ("POST", "versions/1/restore/", None),
    ("POST", "test/", {"trigger": "n1"}),
    ("GET", "examples/?trigger=n1", None),
    ("POST", "run/", {}),
    ("GET", "runs/", None),
    ("DELETE", "", None),
]


def test_who_may_call(office, sara):
    rule = flow(sara, office.web, START, value("n2", SECRET))
    run = start(rule)
    runs = [("GET", f"automation/runs/{run.id}/"), ("POST", f"automation/runs/{run.id}/cancel/")]
    runs += [("POST", f"automation/runs/{run.id}/again/")]
    nobody = caller(office.adam), caller(office.vera)
    for call in nobody:
        for method, end, body in ADDRESSES:
            hidden = call(method, f"{ROOT}{rule.id}/{end}", body)
            unknown = call(method, f"{ROOT}{uuid4()}/{end}", body)
            assert hidden.status_code == unknown.status_code == 404, (method, end)
            assert hidden.json() == unknown.json()
        for method, path in runs:
            assert call(method, path).status_code == 404, path
        for body in ({"place": {"project": str(office.web.id)}}, {"place": None}, {"place": ORG}):
            assert call("POST", ROOT, body).status_code in (403, 404)
        assert call("GET", "automation/catalogue/").status_code in (403, 404)
        assert call("GET", f"automation/catalogue/?project={office.web.id}").status_code in (403, 404)
    # Finance is closed to Adam: it looks as if it were not there.
    there, nowhere = (nobody[0]("POST", ROOT, {"place": {"project": str(id)}}) for id in (office.finance.id, uuid4()))
    assert there.status_code == nowhere.status_code == 404 and there.json() == nowhere.json()


def test_the_data_of_a_run_is_for_its_author(office, sara, lina):
    Field.objects.create(scope_type="project", project=office.web, type="number", name_en="Weight")
    task = make_task(office.web, SECRET)
    nodes = (
        node("n1", "task_created"),
        node("n2", "set_values", rows=[{"name": "list", "value": '{{ "a,b" | split: "," }}'}]),
        node("n3", "for_each", list="{{ steps.n2.list }}"),
        node("n4", "task_comment", text=f"{SECRET} {{{{ loop.item }}}}"),
        node("n5", "task_comment", item="WEB-999", text="x", on_error="path"),
        value("n6", "{{ steps.n5.message }}"),
    )
    rule = flow(sara, office.web, *nodes, lines="n1 n2, n2 n3, n3:each n4, n3:done n5, n5:error n6")
    run = flows.test(sara, rule.id, seen(rule, trigger="n1", item=str(task.id), preview=False))
    settle()
    path = f"automation/runs/{run.id}/"
    own, other = (caller(user)("GET", path).json() for user in (sara, lina))
    assert SECRET in json.dumps(own["steps"]) and own["steps"][0]["output"]["task"]["title"] == SECRET
    assert other["private"] and SECRET not in json.dumps(other["steps"])
    assert [(step["node"], step["status"]) for step in other["steps"]] == [
        ("n1", "done"), ("n2", "done"), ("n3", "done"), ("n4", "done"), ("n5", "failed"), ("n6", "done"),
    ]  # fmt: skip
    # Neither the values, nor how many there were, nor which way they went.
    assert all(step["input"] is step["output"] is None and step["path"] == "" for step in other["steps"])
    assert all(step["port"] is None for step in other["steps"][1:])
    assert caller(lina)("POST", path + "again/").status_code == 404
    [row] = caller(lina)("GET", f"{ROOT}{rule.id}/runs/").json()["results"]
    assert SECRET not in json.dumps(row) and row["item"]["ref"] == "WEB-1"


def test_a_run_can_be_opened_before_it_starts(office, sara, lina):
    rule = flow(sara, office.web, START, value("n2", "a"))
    path = f"automation/runs/{flows.test(sara, rule.id, seen(rule, trigger='n1')).id}/"
    early = caller(sara)("GET", path).json()
    assert (early["status"], early["steps"]) == ("waiting", [])
    assert caller(sara)("GET", f"{ROOT}{rule.id}/runs/").json()["results"] == []
    assert caller(office.adam)("GET", path).status_code in (403, 404)
    settle()
    after = caller(sara)("GET", path).json()
    assert after["status"] == "done" and [step["node"] for step in after["steps"]] == ["n1", "n2"]


def test_a_manager_who_sees_less_sees_less(office, sara, lina):
    """A field that only Sara sees is named by a flow. It is not there for Lina."""
    field = Field.objects.create(scope_type="project", project=office.web, type="number", name_en="Salary")
    from projectzero.items.field_models import FieldRole
    from projectzero.org import roles

    give(sara, "manager", {"project": office.web.id})
    FieldRole.objects.create(field=field, role=roles.builtin("manager"), can_view=True)
    changes = [{"key": f"customproperty_{field.id}", "value": 1}]
    rule = flow(sara, office.web, node("n1", "task_created"), node("n2", "task_update", changes=changes))
    call = caller(lina)
    assert call("GET", f"{ROOT}{rule.id}/").status_code == 404
    assert call("GET", "automation/rules/").json()["results"] == []
    make_task(office.web)
    settle()
    run = FlowRun.objects.get()
    assert run.status == "done" and call("GET", f"automation/runs/{run.id}/").status_code == 404


def test_rights_are_checked_at_every_step(office, sara):
    """Sara may write in Finance when she publishes, and not any more when the flow runs."""
    grant = give(sara, "editor", {"project": office.finance.id})
    make = node("n2", "task_create", project=str(office.finance.id), title="New")
    rule = flow(sara, office.web, START, make, node("n3", "task_find", project=str(office.finance.id)))
    assert start(rule).status == "done"
    take(grant)
    late = run.begin(rule.live, "n1", source="event", author=sara)
    settle()
    late.refresh_from_db()
    assert (late.status, late.error) == ("failed", "unavailable")


def test_testing_through_the_address(office, sara):
    task = make_task(office.web, "Ship it")
    hidden = make_task(office.finance, SECRET)
    rule = draft(sara, office.web, node("n1", "task_created"), node("n2", "task_comment", text="Hi"))
    call, path = caller(sara), f"{ROOT}{rule.id}/"
    listed = call("GET", path + "examples/?trigger=n1").json()["results"]
    assert listed == [{"id": str(task.id), "code": "WEB-1", "title": "Ship it"}]
    for item in (None, str(hidden.id), "FIN-1", str(uuid4()), "x"):
        reply = call("POST", path + "test/", seen(rule, trigger="n1", item=item, preview=True))
        assert refusal(reply) == (422, "choose_an_item") and SECRET not in reply.content.decode()
    reply = call("POST", path + "test/", seen(rule, trigger="n1", item="WEB-1", preview=False))
    assert reply.status_code == 201 and reply.json()["preview"] is False
    settle()
    assert IssueComment.objects.count() == 1
    for body in ({"trigger": "n9"}, {"trigger": "n1", "until": "n9"}, {"trigger": "n1", "preview": "yes"}):
        assert call("POST", path + "test/", seen(rule, **body)).status_code == 422, body
    assert call("POST", path + "test/", []).status_code == 422


def test_runs_come_in_pages(office, sara, monkeypatch):
    from projectzero.auto import flow_views

    monkeypatch.setattr(flow_views, "PAGE", 2)
    rule = flow(sara, office.web, START, value("n2", "a"))
    made = [str(start(rule).id) for _ in range(3)]
    call, path = caller(sara), f"{ROOT}{rule.id}/runs/"
    first = call("GET", path).json()
    second = call("GET", f"{path}?cursor={first['next_cursor']}").json()
    assert [row["id"] for row in first["results"] + second["results"]] == made[::-1]
    assert second["next_cursor"] is None
    assert call("GET", path + "?status=failed").json()["results"] == []
    assert call("GET", path + "?status=x").status_code == 422
    assert call("GET", path + "?cursor=x").status_code == 422


@pytest.mark.parametrize("body", [None, [], "x", {"name": 1}, {"graph": 1}, {"graph": {"nodes": [{}], "edges": []}}])
def test_whatever_is_sent_is_answered(office, sara, body):
    rule, call = draft(sara, office.web, START), caller(sara)
    more = {"place": {"project": str(office.web.id)}} | body if isinstance(body, dict) else body
    assert 400 <= call("POST", ROOT, more).status_code < 500
    for method, end in (("PATCH", ""), ("POST", "publish/"), ("POST", "state/"), ("POST", "test/"), ("POST", "run/")):
        assert call(method, f"{ROOT}{rule.id}/{end}", body).status_code < 500, end


# Classic rules.


def classic(office, sara, **more):
    return Rule.objects.create(
        **{
            "author": sara,
            "project": office.web,
            "name": "Old",
            "state": "on",
            "trigger": {"kind": "created"},
            "conditions": {"and": [{"priority__in": "high"}]},
            "actions": [
                {"kind": "comment", "text": "About {code}: {title}"},
                {"kind": "assign", "mode": "add", "user_ids": [str(office.lina.id)]},
                {"kind": "set_field", "key": "target_date", "value": {"relative": "in:3:d"}},
                {"kind": "create_task", "project_id": str(office.web.id), "title": "Check {code}", "description": ""},
            ],
        }
        | more
    )


def test_a_classic_rule_is_shown_as_a_flow_and_keeps_running(office, sara):
    rule, call = classic(office, sara), caller(sara)
    path = f"{ROOT}{rule.id}/"
    shown = call("GET", path).json()
    assert shown["classic"] and shown["problems"] == [] and shown["published"] is None and shown["state"] == "on"
    kinds = [each["kind"] for each in shown["graph"]["nodes"]]
    assert kinds == ["task_created", "only_if", "task_comment", "task_assign", "task_update", "task_create"]
    [row] = call("GET", "automation/rules/").json()["results"]
    assert (row["flow"], row["steps"], row["actions"]) == (False, kinds, rule.actions)
    # Reading changed nothing, and neither does a draft.
    rule.refresh_from_db()
    assert rule.graph is None
    call("PATCH", path, {"graph": shown["graph"], "updated_at": shown["updated_at"]})
    make_task(office.web, "One", priority="high")
    settle()
    # The task that it made has no priority.
    assert sorted(rule.runs.values_list("outcome", flat=True)) == ["done", "skipped"] and not FlowRun.objects.exists()


def test_a_published_classic_rule_does_the_same(office, sara):
    rule, call = classic(office, sara), caller(sara)
    published = call("POST", f"{ROOT}{rule.id}/publish/", seen(rule, state="on"))
    assert published.status_code == 200, published.content
    assert not published.json()["classic"]
    task = make_task(office.web, "One", priority="high")
    make_task(office.web, "Two", priority="low")
    settle()
    assert not rule.runs.exists()
    # The task that it makes has no priority, so it ends at the condition.
    done = [run for run in FlowRun.objects.all() if run.steps.count() == 5]
    assert [run.issue_id for run in done] == [task.id] and done[0].status == "done", done[0].error
    task.refresh_from_db()
    assert task.assignees.get() == office.lina and task.target_date
    assert "About {code}: {title}" in IssueComment.objects.get(issue=task).comment_html
    assert office.web.project_issue.filter(name="Check WEB-1").exists()
    # The old editor cannot overwrite it.
    reply = call("PATCH", f"automation/rules/{rule.id}/", {"actions": rule.actions})
    assert refusal(reply) == (409, "is_flow")


# What the canvas is drawn from.


def test_the_catalogue_has_words_for_everything(office, sara, make_user):
    give(sara, ["org.settings.manage"], ORG)
    keys = set(i18n.catalogue("en", "flows"))
    for language in ("en", "ar"):
        sara.profile.language = language
        sara.profile.save()
        for place in (f"?project={office.web.id}", ""):
            found = caller(sara)("GET", "automation/catalogue/" + place).json()
            assert {step["group"] for step in found["steps"]} <= {group["key"] for group in found["groups"]}
            for step in found["steps"]:
                fields = [each for field in step["fields"] for each in (field, *field["item_fields"])]
                named = [step, *step["ports"], *fields, *(each for field in fields for each in field["options"])]
                assert all(each["label"] for each in named), (step["kind"], named)
                assert step["text"] and step["available"] == (step["why"] is None)
                off = {"script": "not_allowed_here", **dict.fromkeys(("ai_write", "ai_extract", "ai_choose"), "ai_off")}
                assert (step["why"] or {}).get("code") == off.get(step["kind"])
    kinds = {step["kind"] for step in found["steps"]}
    assert kinds == steps.KINDS.keys()
    project = caller(sara)("GET", f"automation/catalogue/?project={office.web.id}").json()["steps"]
    assert "request_submitted" not in {step["kind"] for step in project}
    assert not any(field["key"] == "where" for step in project for field in step["fields"])
    used = {f"{part}.{step}" for step in kinds for part in ("step", "about")}
    assert used <= keys
    assert {key for key in keys if key.startswith(("step.", "about."))} == used


def test_every_example_can_be_started_from(office, sara, desk):
    """What is missing is only what nobody else can choose."""
    give(sara, ["org.settings.manage"], ORG)
    call = caller(sara)
    listed = call("GET", "automation/examples/").json()["results"]
    assert len(listed) >= 8 and len({each["key"] for each in listed}) == len(listed)
    needs = {each["key"]: each["needs"] for each in listed if each["needs"]}
    assert len(needs) >= 4 and {need for found in needs.values() for need in found} <= {"ai", *connections.KINDS}
    for each in listed:
        assert each["title"] and each["text"] and each["group"], each["key"]
        assert each["steps"] == [n["kind"] for n in each["graph"]["nodes"]] or set(each["steps"])
        made = call("POST", ROOT, {"place": None, "example": each["key"]})
        assert made.status_code == 201, (each["key"], made.content)
        made = made.json()
        assert made["name"] == each["title"] and made["place"] == ORG
        assert {problem["code"] for problem in made["problems"]} <= {"required", "ai_off"}, (
            each["key"],
            made["problems"],
        )
    assert call("POST", ROOT, {"place": None, "example": "nothing"}).status_code == 404
    assert {each["key"] for each in examples.every("ar")} == {each["key"] for each in listed}
