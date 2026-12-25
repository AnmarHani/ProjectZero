# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

import json
from uuid import uuid4

import pytest

from projectzero.ai import limits
from projectzero.ai.connection_models import AICapabilityAssignment, AIConnection
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.org import changes, departments
from projectzero.tests.contract.test_card_data import org  # noqa: F401
from projectzero.tests.desk import caller, desk, person, publish, send  # noqa: F401
from projectzero.tests.give import give
from plane.db.models import Issue, IssueComment, Profile

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "ai_connections")]

URL = "dashboards/ai-draft/"
BODY = {"prompt": "Count visible work items", "mode": "dashboard"}
COUNT = {"source": "work_items", "measures": [{"fn": "count"}]}


@pytest.fixture
def connection(fake_ai):
    return AIConnection.objects.create(
        name="Draft model",
        base_url=fake_ai.url,
        model="dashboard-draft",
        last_test_report={"address": fake_ai.url, "model": "dashboard-draft", "schema_ok": True},
    )


@pytest.fixture
def enabled(connection, fake_ai):
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)
    AICapabilityAssignment.objects.update_or_create(capability="dashboards", defaults={"connection": connection})
    return fake_ai


def widget(title, spec=COUNT, kind="number"):
    return {"title": title, "kind": kind, "spec": spec}


def answer(provider, *widgets, title="Work review"):
    provider.says = json.dumps({"title": title, "widgets": widgets}, ensure_ascii=False)


def test_ai_draft_is_off_even_when_another_type_has_a_connection(workspace, make_user, connection, fake_ai):
    AICapabilityAssignment.objects.update_or_create(capability="text", defaults={"connection": connection})
    AICapabilityAssignment.objects.update_or_create(capability="dashboards", defaults={"connection": None})
    ask = caller(make_user("viewer@example.org"))
    assert ask("GET", URL).status_code == 404
    assert ask("POST", URL, BODY).status_code == 404
    assert fake_ai.requests == []


def test_draft_sends_visible_schema_without_item_request_or_person_details(workspace, org, enabled):
    with changes.change(workspace.owner) as change:
        department = departments.create(change, code="IT", name_en="IT", name_ar="تقنية المعلومات")
    give(org.omar, "manager", {"department": department.id})
    laptop = publish(org.omar, department)
    item = Issue.objects.filter(project=org.proj_a).first()
    item_title, description, comment = "Private item marker", "Private description marker", "Private comment marker"
    Issue.objects.filter(pk=item.id).update(name=item_title, description_html=f"<p>{description}</p>")
    IssueComment.objects.create(
        issue=item, project=item.project, workspace=item.workspace, actor=org.omar, comment_html=f"<p>{comment}</p>"
    )
    request_title, request_text = "Private request marker", "Private answer marker"
    send(org.huda, laptop, title=request_title, text=request_text)

    ask = org.call["Omar"]
    assert ask("GET", URL).json() == {"enabled": True}
    answer(enabled, widget("Work items"))
    response = ask("POST", URL, BODY)
    assert response.status_code == 200, response.content
    [sent] = enabled.requests
    assert sent["model"] == "dashboard-draft"
    assert "response_format" in sent
    payload = json.dumps(sent["messages"], ensure_ascii=False)
    for shown in (
        BODY["prompt"],
        org.proj_a.name,
        str(org.score.id),
        org.score.name_en,
        laptop.item_type.name_en,
    ):
        assert shown in payload
    for hidden in (
        org.proj_b.name,
        str(org.proj_b.id),
        org.salary.name_en,
        str(org.salary.id),
        org.omar.email,
        org.huda.email,
        item_title,
        description,
        comment,
        request_title,
        request_text,
    ):
        assert hidden not in payload


@pytest.mark.parametrize(
    ("language", "prompt", "title"),
    [("en", "Count my work items", "Work review"), ("ar", "احسب عناصر العمل", "مراجعة العمل")],
)
def test_only_valid_bilingual_widget_drafts_can_be_previewed_without_saving(org, enabled, language, prompt, title):
    Profile.objects.filter(user=org.omar).update(language=language)
    hidden_key = f"customproperty_{org.salary.id}"
    answer(
        enabled,
        widget(title),
        widget("Unsupported source", COUNT | {"source": "invalid_source"}),
        widget("Restricted measure", COUNT | {"measures": [{"fn": "sum", "key": hidden_key}]}),
        widget("Restricted filter", COUNT | {"filters": {f"{hidden_key}__gte": "10"}}),
        title=title,
    )
    ask = org.call["Omar"]
    body = BODY | {"prompt": prompt, "scope": {"project_id": str(org.proj_a.id)}}
    response = ask("POST", URL, body)
    assert response.status_code == 200, response.content
    draft = response.json()
    assert draft["title"] == title
    assert prompt in json.dumps(enabled.requests[-1]["messages"], ensure_ascii=False)
    assert draft["warnings"] and all(isinstance(message, str) and message for message in draft["warnings"])
    assert any("\u0600" <= char <= "\u06ff" for char in " ".join(draft["warnings"])) is (language == "ar")
    assert hidden_key not in response.content.decode()
    [valid] = draft["widgets"]
    assert valid["kind"] == "number" and valid["title"] == title
    assert valid["spec"]["filters"] == {"project_id": str(org.proj_a.id)}
    preview = ask("POST", "dashboards/preview/", {"kind": valid["kind"], "spec": valid["spec"]})
    assert preview.status_code == 200, preview.content
    assert preview.json()["error"] is None
    assert preview.json()["total"]["values"] == [3]
    assert not Dashboard.objects.filter(owner=org.omar).exists()
    assert not Card.objects.filter(dashboard__owner=org.omar).exists()

    created = ask("POST", "dashboards/", {"name": {language: title}})
    assert created.status_code == 201, created.content
    path = f"dashboards/{created.json()['id']}/cards/"
    saved = ask("POST", path, valid | {"layout": {"x": 0, "y": 0, "w": 6, "h": 4}})
    assert saved.status_code == 201, saved.content
    assert Card.objects.get(pk=saved.json()["id"]).title == title


def test_ineligible_scope_and_noneditable_dashboard_never_reach_provider(org, enabled):
    dashboard = Dashboard.objects.create(owner=org.sara, name_en="Sara's dashboard")
    body = BODY | {"mode": "widget", "dashboard_id": str(dashboard.id)}
    ask = org.call["Omar"]
    assert ask("POST", URL, BODY | {"scope": {"project_id": str(org.proj_b.id)}}).status_code == 404
    assert ask("POST", URL, BODY | {"scope": {"project_id": str(uuid4())}}).status_code == 404
    assert ask("POST", URL, body).status_code == 404
    grant = {"sharing": {"view": [person(org.omar)], "edit": []}}
    assert org.call["Sara"]("PATCH", f"dashboards/{dashboard.id}/", grant).status_code == 200
    assert ask("POST", URL, body).status_code == 403
    assert enabled.requests == []


def test_draft_department_scope_limits_the_schema_and_the_live_preview(desk, enabled):
    send(desk.sara, desk.laptop)
    answer(enabled, widget("Requests in IT", COUNT | {"source": "requests"}))
    ask = caller(desk.mona)
    response = ask("POST", URL, BODY | {"scope": {"department_id": str(desk.it.id)}})
    assert response.status_code == 200, response.content
    [draft] = response.json()["widgets"]
    assert draft["spec"]["filters"] == {"department": str(desk.it.id)}
    [sent] = enabled.requests
    metadata = json.loads(sent["messages"][-1]["content"])
    assert metadata["projects"] == {}
    assert set(metadata["departments"]) == {str(desk.it.id)}
    preview = ask("POST", "dashboards/preview/", {"kind": draft["kind"], "spec": draft["spec"]})
    assert preview.status_code == 200, preview.content
    assert preview.json()["error"] is None
    assert preview.json()["total"]["values"] == [1]


@pytest.mark.parametrize("prompt", ["", "   ", "x" * 2001])
def test_invalid_prompt_is_rejected_without_a_provider_call(org, enabled, prompt):
    response = org.call["Omar"]("POST", URL, BODY | {"prompt": prompt})
    assert response.status_code == 422, response.content
    assert enabled.requests == []


def test_malformed_model_output_is_retried_once_and_never_saved(org, enabled):
    enabled.says = "This is not a JSON draft."
    response = org.call["Omar"]("POST", URL, BODY)
    assert response.status_code == 502, response.content
    assert response.json()["code"] == "ai_unreadable"
    assert len(enabled.requests) == 2
    assert not Dashboard.objects.filter(owner=org.omar).exists()


def test_widget_mode_returns_one_widget_and_leaves_the_existing_dashboard_alone(org, enabled):
    dashboard = Dashboard.objects.create(owner=org.omar, name_en="My dashboard")
    ask = org.call["Omar"]
    path = f"dashboards/{dashboard.id}/"
    before = ask("GET", path).json()
    answer(enabled, widget("First"), widget("Second", kind="bar", spec=COUNT | {"group_by": {"key": "state__group"}}))
    body = {"prompt": "Draft one work item widget", "mode": "widget", "dashboard_id": str(dashboard.id)}
    response = ask("POST", URL, body)
    assert response.status_code == 200, response.content
    [draft] = response.json()["widgets"]
    assert draft["kind"] in {"number", "bar"}
    assert response.json()["warnings"]
    assert ask("GET", path).json() == before
