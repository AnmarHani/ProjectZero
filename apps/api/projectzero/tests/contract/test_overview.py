# SPDX-License-Identifier: AGPL-3.0-only

import re

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.ins import overview
from projectzero.org import changes, departments
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

URL = "/api/pz/overview/"
MARKER = "Salary of the new director"


@pytest.fixture
def web(workspace):
    made = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    made.todo = State.objects.create(name="Todo", project=made, default=True)
    made.triage = State.objects.create(name="Triage", project=made, group="triage", is_triage=True)
    return made


@pytest.fixture
def sara(make_user, web):
    sara = make_user("sara@example.com", display_name="Sara")
    give(sara, "manager", {"project": web.id})
    return sara


@pytest.fixture
def items(web, sara):
    """Three that count, and one for each reason not to."""

    def item(**kw):
        values = {"name": MARKER, "description_html": f"<p>{MARKER}</p>", "state": web.todo, "project": web, **kw}
        return Issue.objects.create(**values)

    made = [item(), item(), item(parent=None, priority="high")]
    IssueAssignee.objects.create(issue=made[0], assignee=sara, project=web)
    item(is_draft=True)
    item(archived_at=timezone.now().date())
    item(state=web.triage)
    Issue.objects.filter(id=item().id).delete()
    return made


@pytest.fixture
def ask(make_user, workspace):
    """The answer to an org admin without a role in any project, or to somebody with these permissions."""

    def run(*permissions, status=200):
        person = make_user(f"{len(permissions)}@example.com", display_name="Huda")
        give(person, list(permissions) or "admin", ORG)
        client = Client()
        client.force_login(person)
        answer = client.get(URL)
        assert answer.status_code == status, answer.content
        return answer

    return run


def test_an_org_admin_sees_numbers_names_and_managers(ask, web, sara, items, make_user):
    omar, gone = make_user("omar@example.com", display_name="Omar"), make_user("gone@example.com", is_active=False)
    for person in (omar, gone):
        give(person, "editor", {"project": web.id})
    empty = Project.objects.create(
        name="Archive", identifier="ARC", workspace=web.workspace, network=0, archived_at=timezone.now()
    )
    answer = ask()
    assert answer.json() == {
        "requests": [],
        "projects": [
            {"id": str(empty.id), "name": "Archive", "managers": [], "task_count": 0, "member_count": 0},
            {
                "id": str(web.id),
                "name": "Website",
                "managers": [{"id": str(sara.id), "display_name": "Sara"}],
                "task_count": 3,
                "member_count": 2,
            },
        ],
    }
    text = answer.content.decode()
    assert MARKER not in text and not any(str(item.id) in text for item in items)


@pytest.mark.feature("access")
def test_the_queue_of_a_department_is_no_project(ask, web, sara):
    with changes.change(sara, "x") as ch:
        departments.create(ch, code="IT", name_en="IT")
    assert Project.objects.count() == 2
    assert [project["name"] for project in ask().json()["projects"]] == ["Website"]


def test_no_text_of_an_item_is_read(items):
    """Not even by the database: of the items only what is counted and what decides whether it counts."""
    with CaptureQueriesContext(connection) as queries:
        overview.counts()
    read = {column for query in queries for column in re.findall(r'"issues"\."(\w+)"', query["sql"])}
    assert read == {"id", "project_id", "state_id", "deleted_at", "archived_at", "is_draft"}
    assert not any("issue_assignees" in query["sql"] for query in queries)


def test_only_who_may_see_the_overview_gets_it(ask):
    assert ask("org.settings.manage", status=403).json()["code"] == "forbidden"
    ask("org.overview.read", "org.jobs.read")


def test_a_later_feature_adds_its_numbers(monkeypatch):
    monkeypatch.setattr(overview, "_sources", {})
    overview.register_source("requests", lambda: [{"status": "open", "count": 2}])
    assert overview.counts() == {"requests": [{"status": "open", "count": 2}], "projects": []}
    with pytest.raises(ValueError, match="already"):
        overview.register_source("requests", list)
