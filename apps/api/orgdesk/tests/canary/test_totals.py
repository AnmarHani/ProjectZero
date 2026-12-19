# SPDX-License-Identifier: AGPL-3.0-only

"""A marker cannot show that a total is wrong. So every answer is compared with the answer the same person would get
if the project or the queue they cannot open did not exist. Any difference tells them something: a count, an ID, a
status."""

import json
import re
from collections import defaultdict
from functools import partial

import pytest
from django.test import RequestFactory

from orgdesk.core.errors import not_found_response
from orgdesk.org import changes
from orgdesk.org.models import Department
from orgdesk.req.content.comments import PRIVATE
from orgdesk.req.models import Request, Status
from orgdesk.tests.canary.allow import ALLOW, KNOWN
from orgdesk.tests.canary.calls import COUNT_ROUTES, ORG_ADMIN_ROUTES
from plane.db.models import IssueComment, Notification, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("NFR-03")]


TIME = r'"\d{4}-\d\d-\d\dT[^"]*"'


def steady(body):
    """The answer without times, the signatures of links to files, which hold the time too, and the ID of what the call
    itself has made: a settings row that Plane makes when it is first read, a comment, a draft, a folder, time on an
    item, the work that a schedule was told to make now. Since when the jobs have waited is told only once they have
    waited for some minutes. A team's invite link is new each time."""
    body = re.sub(r'X-Amz-[^"]*', "", re.sub(TIME, '"time"', body))
    body = re.sub(r'/join/[\w-]+"', '/join/new"', body)
    body = body.replace('"waiting_since":"time"', '"waiting_since":null')
    made = r'"id":"[0-9a-f-]{36}"(?=,"(created_at":"time"|comment_html"|number"|name":{"en":"x"|item_id"))'
    body = re.sub(r'"last_root_id":"[0-9a-f-]{36}"', '"last_root_id":"new"', body)
    return re.sub(made, '"id":"new"', body)


def _remove_project(project):
    """As if it did not exist, or as if the department whose queue it is had none."""
    Request.objects.system("test").filter(department__queue_project=project).delete()
    Status.objects.filter(department__queue_project=project).delete()
    with changes.automatic():
        Department.objects.filter(queue_project=project).update(queue_project=None)
    Project.all_objects.filter(pk=project).delete()


def _remove_request(request_id):
    Request.objects.system("test").get(pk=request_id).issue.delete(soft=False)


def _remove_private_note(request_id):
    """With what people were told of it."""
    assert IssueComment.objects.filter(issue=request_id, access=PRIVATE).delete() == 1
    Notification.objects.filter(entity_identifier=request_id, title__contains="private note").delete()


@pytest.fixture(scope="module")
def ask_without(clients, ask_all, answers):
    """`ask_without(key, change)`: what those get who may not see `key`, after `change` has removed it. Left out are the
    calls that they get the general "not found" from. It is what they get for a thing that does not exist."""
    body = not_found_response(RequestFactory().get("/")).content.decode()

    def ask(key, change, only=lambda call: True):
        return ask_all(
            [person for person in clients if person not in ALLOW[key]],
            change,
            lambda person, call: only(call) and answers[person, call][:2] != (404, body),
        )

    return ask


@pytest.fixture(scope="module")
def without(canary, ask_without):
    """Answers without project A, and without the queue."""
    return [ask_without(f"item_{side}", partial(_remove_project, canary.ids[side].project)) for side in ("a", "q")]


@pytest.fixture(scope="module")
def without_draft(canary, ask_without):
    """Our answers without the request that is still being written."""
    return ask_without(
        "request_draft",
        partial(_remove_request, canary.ids["q"].request_draft),
        # A new grant has another ID each time.
        lambda call: call.route.startswith("api/od/") and call.name != "POST api/od/grants/",
    )


@pytest.fixture(scope="module")
def without_private_notes(canary, ask_without):
    """Our answers about requests, and Plane's about notices, without the note of each request that has one."""
    ids = canary.ids["q"]
    notes = {
        "private_note": ids.request,
        "note_on_request_by_resolver": ids.request_by_resolver,
        "note_on_request_waiting": ids.request_waiting,
    }

    def about_requests(call):
        return call.route.startswith(("api/od/requests/", "api/od/me/")) or "/notifications/" in call.route

    return [ask_without(key, partial(_remove_private_note, id), about_requests) for key, id in notes.items()]


def test_no_answer_depends_on_a_project_the_person_cannot_open(answers, without):
    different = defaultdict(list)
    for (person, call), answer in (pair for found in without for pair in found.items()):
        before = answers[person, call]
        if (before.status, steady(before.body)) != (answer.status, steady(answer.body)):
            different[person, call.name].append((call.url, before.body[:300], answer.body[:300]))
    new = {
        (person, name): examples
        for (person, name), examples in different.items()
        if not {(person, name), ("*", name)} & {*KNOWN, *COUNT_ROUTES}
    }
    assert new == {}
    places = {*different, *(("*", name) for _, name in different)}
    assert set(COUNT_ROUTES) - places == set(), "No longer needed: remove these from COUNT_ROUTES in calls.py"


@pytest.mark.fr("FR-11.2")
def test_nobody_can_tell_that_a_request_is_being_written(answers, without_draft):
    """Not even those who will read it once it is sent."""
    different = {
        (person, call.name)
        for (person, call), answer in without_draft.items()
        if (answer.status, steady(answer.body)) != (answers[person, call].status, steady(answers[person, call].body))
    }
    assert different == set()


@pytest.mark.fr("FR-13.6")
def test_nobody_can_tell_that_there_is_a_private_note(answers, without_private_notes):
    """Neither the requester nor an approver, also when they resolve or manage such requests."""
    different = {
        (person, call.name)
        for (person, call), answer in (pair for found in without_private_notes for pair in found.items())
        if (answer.status, steady(answer.body)) != (answers[person, call].status, steady(answers[person, call].body))
    }
    assert different == set()


def without_texts(value):
    """Every number in an answer, and how many entries each list has."""
    if isinstance(value, dict):
        return {key: without_texts(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [without_texts(inner) for inner in value]
    return "text" if isinstance(value, str) else value


@pytest.mark.fr("FR-04.7")
def test_an_org_admin_counts_no_more_than_anyone_else(calls, answers):
    """Outside our own addresses, where they manage people and access, they are an employee like any other. They may
    also create a project."""

    def totals(person, call):
        answer = answers[person, call]
        is_json = "application/json" in answer.headers and answer.body
        return answer.status, without_texts(json.loads(answer.body)) if is_json else answer.body

    create = "POST api/workspaces/<str:slug>/projects/"
    planes = [call for call in calls if not call.route.startswith("api/od/") and call.name != create]
    different = {
        call.name for call in planes if totals("org_admin_no_other_grant", call) != totals("unrelated_employee", call)
    }
    assert different == set(ORG_ADMIN_ROUTES)
    assert any(totals("member", call) != totals("unrelated_employee", call) for call in planes)


@pytest.mark.fr("FR-20.10")
def test_the_canary_dashboard_card_counts_only_what_each_person_may_open(calls, answers, without):
    """Every persona computes the canary dashboard card, and no hidden project changes its numbers."""
    card_route = "POST api/od/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/"
    card_calls = [call for call in calls if call.name == card_route]
    assert card_calls
    different = [
        (person, call.url)
        for found in without
        for (person, call), answer in found.items()
        if call.name == card_route
        and (answers[person, call].status, steady(answers[person, call].body)) != (answer.status, steady(answer.body))
    ]
    assert different == []
    # Both the owner and the person in another project computed the shared card with 200 and no error.
    for person in ("member", "member_of_another_project"):
        ok = [json.loads(answers[person, call].body) for call in card_calls if answers[person, call].status == 200]
        assert ok and all(body["error"] is None and body["total"]["count"] >= 0 for body in ok)


@pytest.mark.fr("FR-20.7", "FR-20.10")
def test_the_canary_request_card_counts_only_what_each_person_may_open(calls, answers):
    """Every persona previews the canary request card; drafts are excluded and each sees only their own rows."""
    preview_route = "POST api/od/dashboards/preview/"
    req_calls = [
        call for call in calls if call.name == preview_route and json.loads(call.body)["spec"]["source"] == "requests"
    ]
    assert req_calls
    expected_counts = {
        "requester": 2,
        "resolver": 2,
        "approver": 1,
        "department_manager": 3,
        "manager_who_approves": 3,
    }
    for person in {p for p, _ in answers}:
        if person in ("anonymous", "deactivated_person"):
            continue
        want = expected_counts.get(person, 0)
        for call in req_calls:
            ans = answers[person, call]
            assert ans.status == 200, (person, call.body)
            body = json.loads(ans.body)
            assert body["error"] is None, (person, body)
            assert body["total"]["count"] == want, (person, call.body, body["total"])
            if want == 0:
                assert body["groups"] == [], (person, body["groups"])
