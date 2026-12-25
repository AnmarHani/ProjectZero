# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""What the addresses for programs promise besides the rights: one way to page, one form of a refusal, the text of a
doc, and the reference that tells of it all."""

import json

import pytest
from django.core.cache import cache
from django.db.models.signals import post_save
from django.test import Client
from django.utils import timezone

from projectzero.api.reference import by_hand, operations, shapes
from projectzero.org.tokens import doc_text
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import program
from plane.db.models import Issue, IssueDescriptionVersion, Label, Page, ProjectPage

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


@pytest.fixture
def call(office):
    return program(office.sara)


def pages(call, path, limit):
    """The names on each page."""
    found, cursor = [], ""
    while cursor is not None:
        answer = call("GET", f"{path}?limit={limit}&order_by=created_at&cursor={cursor}")
        assert answer.status_code == 200, answer.content
        page = answer.json()
        assert page.keys() == {"results", "next_cursor", "total_count"}
        found.append([row["name"] for row in page["results"]])
        cursor = page["next_cursor"]
    return found, page["total_count"]


def test_every_list_has_the_same_pages(office, call):
    """The first list is paged by its view and the second is cut here."""
    for number in range(5):
        Issue.objects.create(project=office.web, name=f"Item {number}", state=office.web.states["unstarted"])
        Label.objects.create(project=office.web, workspace=office.workspace, name=f"Label {number}")
    for path, name in ((f"projects/{office.web.id}/work-items", "Item"), ("project-labels", "Label")):
        found, total = pages(call, path, 2)
        assert [len(page) for page in found] == [2, 2, 1] and total == 5
        assert sorted(sum(found, [])) == [f"{name} {number}" for number in range(5)]
    whole = call("GET", f"projects/{office.web.id}/work-items").json()
    assert (len(whole["results"]), whole["next_cursor"]) == (5, None)


@pytest.mark.feature("docs")
def test_another_limit_leaves_nothing_out(office, call):
    """The size of a page belongs to its cursor."""
    for number in range(5):
        Issue.objects.create(project=office.web, name=f"Item {number}", state=office.web.states["unstarted"])
        page = Page.objects.create(workspace=office.workspace, name=f"Doc {number}", owned_by=office.sara, access=0)
        ProjectPage.objects.create(workspace=office.workspace, project=office.web, page=page)
    for path, name in ((f"projects/{office.web.id}/work-items", "Item"), ("docs", "Doc"), ("projects", None)):
        first = call("GET", f"{path}?limit=2").json()
        found, cursor = first["results"], first["next_cursor"]
        while cursor:
            answer = call("GET", f"{path}?limit=3&cursor={cursor}").json()
            found, cursor = found + answer["results"], answer["next_cursor"]
        assert name is None or sorted(row["name"] for row in found) == [f"{name} {number}" for number in range(5)]


def test_the_answer_to_a_change_has_no_next_page(office, call):
    give(office.sara, "manager", {"project": office.web.id})
    members = [{"member_id": str(person.id), "role": 15} for person in (office.lina, office.adam)]
    answer = call("POST", f"projects/{office.web.id}/members?limit=1", {"members": members})
    assert answer.status_code == 201, answer.content
    assert (len(answer.json()["results"]), answer.json()["next_cursor"]) == (2, None)


@pytest.mark.feature("forms")
def test_a_program_cannot_have_a_form_written(office, call):
    answer = call("POST", "forms", {"description": "A lunch survey"})
    assert refusal(answer) == (422, "invalid") and answer.json()["details"]["fields"].keys() == {"description"}


@pytest.mark.feature("automations")
def test_the_example_of_an_automation_lacks_nothing(office, call):
    give(office.sara, "manager", {"project": office.web.id})
    body = json.loads(json.dumps(by_hand.EXAMPLES["POST automation/flows"]))
    body["place"]["project"] = str(office.web.id)
    body["graph"]["nodes"][1]["params"]["to"][1]["person"] = str(office.lina.id)
    made = call("POST", "automation/flows", body)
    assert made.status_code == 201, made.content
    assert made.json()["problems"] == []


def test_a_list_never_comes_in_groups(office, call):
    Issue.objects.create(project=office.web, name="Banner", state=office.web.states["unstarted"])
    path = f"projects/{office.web.id}/work-items?group_by=state_id"
    assert [row["name"] for row in call("GET", path).json()["results"]] == ["Banner"]


def test_a_wrong_limit_is_refused(office, call):
    for query in ("limit=0", "limit=101", "limit=x", "cursor=ox"):
        answer = call("GET", f"projects?{query}")
        assert refusal(answer) == (422, "invalid") and answer.json()["details"]["fields"]


def test_every_refusal_has_the_same_form(office, call):
    web = f"projects/{office.web.id}/work-items"
    nothing = f"{web}/11111111-1111-4111-8111-111111111111"
    answers = {
        400: call("POST", f"{web}/archive-several", {"issue_ids": []}),
        403: program(office.vera)("POST", web, {"name": "x"}),
        404: call("GET", nothing),
        405: call("PUT", web),
        422: call("GET", f"{web}?limit=0"),
    }
    for status, answer in answers.items():
        assert answer.status_code == status, answer.content
        body = answer.json()
        assert body.keys() == {"code", "message", "details"} and body["message"], body
        assert "issue" not in body["message"].lower()
    named = call("POST", web, {"name": ""})
    assert named.status_code == 400 and "name" in named.json()["details"]["fields"]


@pytest.mark.feature("security")
def test_missing_and_closed_look_the_same(office, call):
    paths = [f"projects/{id}/states" for id in (office.finance.id, "11111111-1111-4111-8111-111111111111")]
    answers = [call("GET", path) for path in [*paths, "nothing"]]
    assert {answer.status_code for answer in answers} == {404}
    assert len({answer.content for answer in answers}) == 1


@pytest.mark.feature("docs")
def test_a_program_writes_the_text_of_a_doc(office, call, settings):
    settings.CACHES = LOCMEM
    docs = f"projects/{office.web.id}/docs"
    own_forms = {"description_binary": "eA==", "description_json": {"type": "doc"}}
    made = call("POST", docs, {"name": "Handbook", "description_html": "<p>One</p>", **own_forms})
    assert made.status_code == 201, made.content
    page = Page.objects.get(id=made.json()["id"])
    assert (page.description_binary, page.description_json) == (None, {})
    Page.objects.filter(id=page.id).update(description_binary=b"what the editor kept")

    path = f"{docs}/{page.id}/content"
    answer = call("PATCH", path, {"description_html": "<p>Two</p>", "description_binary": "eA=="})
    assert answer.status_code == 200, answer.content
    page.refresh_from_db()
    # The live server makes its own form anew when somebody opens the doc.
    assert (page.description_html, page.description_binary) == ("<p>Two</p>", None)
    assert call("PATCH", path, {"name": "x"}).status_code == 422
    Page.objects.filter(id=page.id).update(description_binary=b"what the editor kept")
    assert call("PATCH", f"{docs}/{page.id}", {"name": "Guide"}).status_code == 200
    page.refresh_from_db()
    # It holds the name as well.
    assert (page.name, page.description_binary, page.description_html) == ("Guide", None, "<p>Two</p>")
    assert call("PATCH", f"{docs}/{page.id}", {"description_html": "<p>Two</p>"}).status_code == 200
    page.refresh_from_db()
    assert (page.name, page.description_html, page.description_binary) == ("Guide", "<p>Two</p>", None)

    def open_now(instance, **more):
        doc_text.opened(instance.id)

    post_save.connect(open_now, sender=Page)
    try:
        for address, body in ((path, {"description_html": "<p>Late</p>"}), (f"{docs}/{page.id}", {"name": "Late"})):
            cache.clear()
            assert refusal(call("PATCH", address, body)) == (409, "doc_is_open")
    finally:
        post_save.disconnect(open_now, sender=Page)
        cache.clear()

    client = Client()
    client.force_login(office.sara)
    address = f"/api/workspaces/northwind/pages/{page.id}/live-access/?action=edit"
    assert client.get(address).status_code == 200
    assert refusal(call("PATCH", path, {"description_html": "<p>Three</p>"})) == (409, "doc_is_open")
    assert refusal(call("PATCH", f"{docs}/{page.id}", {"name": "Three"})) == (409, "doc_is_open")
    assert call("PATCH", f"{docs}/{page.id}", {"name": "Guide", "labels": []}).status_code == 200
    page.refresh_from_db()
    assert (page.name, page.description_html) == ("Guide", "<p>Two</p>")


@pytest.mark.feature("docs")
def test_a_link_in_an_answer_is_one_that_a_token_opens(office, call):
    page = Page.objects.create(workspace=office.workspace, name="Sizes", owned_by=office.sara, access=0)
    ProjectPage.objects.create(workspace=office.workspace, project=office.web, page=page)
    body = {"name": "a.png", "type": "image/png", "size": 10, "entity_type": "PAGE_DESCRIPTION"}
    made = call("POST", f"projects/{office.web.id}/files", {**body, "entity_identifier": str(page.id)})
    assert made.status_code == 200, made.content
    assert made.json()["asset_url"] == f"/api/v1/projects/{office.web.id}/files/{made.json()['asset_id']}"


def test_a_token_that_only_reads_moves_nothing_on_the_timeline(office, call):
    item = Issue.objects.create(project=office.web, name="Banner", state=office.web.states["unstarted"])
    body = {"action": "read", "ids": [str(item.id)]}
    assert call("POST", "timeline", body).status_code == 200
    assert refusal(program(office.sara, {"work": "read"})("POST", "timeline", body)) == (403, "area_not_given")


def test_the_versions_of_a_text_come_in_pages(office, call):
    item = Issue.objects.create(project=office.web, name="Banner", state=office.web.states["unstarted"])
    for number in range(3):
        IssueDescriptionVersion.objects.create(
            workspace=office.workspace,
            project=office.web,
            issue=item,
            description_html=f"<p>{number}</p>",
            owned_by=office.sara,
            last_saved_at=timezone.now(),
        )
    path = f"projects/{office.web.id}/work-items/{item.id}/description-versions"
    first = call("GET", f"{path}?limit=2").json()
    second = call("GET", f"{path}?limit=2&cursor={first['next_cursor']}").json()
    assert ([len(page["results"]) for page in (first, second)], first["total_count"]) == ([2, 1], 3)
    assert second["next_cursor"] is None


def test_everybody_gets_the_reference(office, call):
    session = caller(office.vera)
    for ask in (session, call):
        tool = ask("GET", "api-reference/?as=openapi")
        assert tool.status_code == 200 and json.loads(tool.content)["openapi"].startswith("3.1")
        assert "attachment" not in tool["Content-Disposition"]
        text = ask("GET", "api-reference/?as=text&lang=en&download=true")
        assert text["Content-Type"].startswith("text/markdown")
        assert 'attachment; filename="projectzero-api.md"' in text["Content-Disposition"]
        arabic = ask("GET", "api-reference/?as=text&lang=ar")
        assert arabic.content != text.content and b"/work-items" in arabic.content
        assert ask("GET", "api-reference/?as=pdf").status_code == 422
    assert Client().get("/api/pz/api-reference/").status_code == 401


def test_the_reference_tells_the_truth_about_a_work_item(office, call):
    """The sweep asks this of every address."""
    [described] = [
        one
        for one in operations()
        if (one["method"], one["path"]) == ("GET", "/api/v1/projects/{project_id}/work-items/{work_item_id}")
    ]
    item = Issue.objects.create(project=office.web, name="Banner", state=office.web.states["unstarted"])
    data = call("GET", f"projects/{office.web.id}/work-items/{item.id}").json()
    assert list(shapes.unknown(described["answer"]["schema"], data)) == []
