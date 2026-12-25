# SPDX-License-Identifier: AGPL-3.0-only

"""Plane shows nothing of a department's queue, whoever asks. The canary sweep looks for its texts in every answer,
these tests at what names the queue itself."""

import json
import re
import uuid

import pytest
from django.test import Client, RequestFactory

from projectzero.core.errors import not_found_response
from projectzero.org import changes, departments
from projectzero.org.models import Grant
from projectzero.org.roles import builtin
from projectzero.tests.give import ORG, give
from projectzero.tests.tokens import every_address, program_client
from plane.db.models import DraftIssue, Issue, UserFavorite

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access"), pytest.mark.feature("access")]

W = "/api/workspaces/northwind/"
PEOPLE = ["department_manager", "org_admin", "member_of_the_department"]


@pytest.fixture
def department(workspace):
    with changes.change(workspace.owner) as ch:
        made = departments.create(ch, code="IT", name_en="Canary desk")
    made.refresh_from_db()
    return made


@pytest.fixture
def queue(department):
    return department.queue_project


@pytest.fixture
def request_in_it(queue):
    return Issue.objects.create(name="CANARY salary", project=queue)


@pytest.fixture
def person(make_user, department, request):
    """Those who come closest to the queue, one after the other."""
    user = make_user(f"{request.param}@example.com")
    if request.param == "department_manager":
        give(user, "manager", {"department": department.id})
    elif request.param == "org_admin":
        give(user, "admin", ORG)
    else:
        with changes.change(user, "test") as ch:
            departments.join(ch, department, user)
    client = Client(raise_request_exception=False)
    client.force_login(user)
    client.user = user
    return client


def send(client, method, url, body=None):
    return client.generic(method, url, json.dumps(body or {}), "application/json")


def not_found():
    return 404, not_found_response(RequestFactory().get("/")).content


@pytest.mark.parametrize("person", PEOPLE, indirect=True)
def test_every_address_that_names_it_answers_not_found(person, queue, request_in_it):
    """All that read and all that write, whoever answers there, and to a program of the person as well."""
    item = {"issue_id": request_in_it.id, "issue_identifier": request_in_it.sequence_id}
    ids = {
        "<uuid:project_id>": item | {"slug": "northwind", "project_id": queue.id},
        "<str:project_identifier>": item | {"slug": "northwind", "project_identifier": queue.identifier},
        "projects/<uuid:pk>/": {"slug": "northwind", "pk": queue.id},
    }
    asked, different, program = set(), {}, program_client(person.user)
    for method, route, pattern, by_program in every_address():
        for name, known in ids.items():
            if name not in route:
                continue
            address = "/" + re.sub(r"<(?:\w+:)?(\w+)>", lambda match: str(known.get(match[1], uuid.uuid4())), pattern)
            response = send(program if by_program else person, method, address)
            asked.add((name, by_program))
            if (response.status_code, response.content) != not_found():
                different[method, pattern] = response.status_code
    assert different == {}
    assert asked == {(name, by_program) for name in ids for by_program in (True, False)}


@pytest.mark.parametrize("person", PEOPLE, indirect=True)
def test_no_list_names_it(person, queue, request_in_it):
    for path in (
        "projects/",
        "projects/details/",
        "project-stats/",
        "states/",
        "issues/",
        "search/?search=canary&workspace_search=true",
        "search/?search=IT&workspace_search=true",
        "entity-search/?query=canary&query_type=project,issue&count=50",
    ):
        response = person.get(W + path)
        assert response.status_code == 200, path
        for hidden in (str(queue.id), str(request_in_it.id), "CANARY", "Canary desk"):
            assert hidden not in response.content.decode(), path


@pytest.mark.parametrize("person", PEOPLE, indirect=True)
def test_the_check_of_a_code_says_only_that_it_is_taken(person, queue):
    response = person.get(f"{W}project-identifiers/?name=it")
    assert response.json()["exists"] == 1
    assert str(queue.id) not in response.content.decode()


@pytest.mark.parametrize("person", PEOPLE, indirect=True)
def test_a_body_that_names_it_is_answered_like_one_that_names_nothing(person, queue, request_in_it):
    nothing = str(uuid.uuid4())
    for path, body in (
        ("draft-issues/", {"name": "x", "project_id": "{project}"}),
        ("user-favorite-projects/", {"project": "{project}"}),
        ("user-favorites/", {"entity_type": "project", "entity_identifier": "{project}", "project_id": "{project}"}),
        ("user-favorites/", {"entity_type": "issue", "entity_identifier": "{issue}", "project_id": "{project}"}),
    ):
        answers = []
        for ids in ({"project": queue.id, "issue": request_in_it.id}, {"project": nothing, "issue": nothing}):
            filled = {key: value.format(**ids) for key, value in body.items()}
            response = send(person, "POST", W + path, filled)
            answers.append((response.status_code, response.content))
        assert answers[0] == answers[1], path
        assert answers[0][0] >= 400, path
    assert not DraftIssue.objects.exists()
    assert not UserFavorite.objects.exists()


@pytest.mark.parametrize("person", PEOPLE, indirect=True)
def test_it_is_no_place_for_a_role(person, queue):
    """Who may not decide about roles gets the same refusal for any project, also for one that does not exist."""

    def answers(project_id):
        place = {"project": str(project_id)}
        body = {"role": str(builtin("reader").id), "audience": [{"kind": "everyone"}], "place": place, "reason": "x"}
        query = json.dumps(place)
        return [
            (response.status_code, response.content)
            for response in (
                send(person, "POST", "/api/pz/grants/", body),
                person.get("/api/pz/grants/", {"place": query}),
                person.get("/api/pz/access/explain/", {"place": query, "person": str(person.user.id)}),
            )
        ]

    assert answers(queue.id) == answers(uuid.uuid4())
    if "org_admin" in person.user.email:
        assert answers(queue.id) == [not_found()] * 3
    assert not Grant.objects.exclude(project=None).exists()
