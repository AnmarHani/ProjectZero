# SPDX-License-Identifier: AGPL-3.0-only

"""A marker cannot show that a total is wrong. So every answer is compared with the answer the same person would get
if the project or the queue they cannot open did not exist. Any difference tells them something: a count, an ID, a
status."""

import json
import re
from collections import defaultdict

import pytest
from django.db import transaction

from orgdesk.org import changes
from orgdesk.org.models import Department
from orgdesk.req.models import Request, Status
from orgdesk.tests.canary.allow import ALLOW, KNOWN
from orgdesk.tests.canary.calls import COUNT_ROUTES, ORG_ADMIN_ROUTES
from orgdesk.tests.canary.sweep import ask_all
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("NFR-03")]


TIME = r'"\d{4}-\d\d-\d\dT[^"]*"'


def steady(body):
    """The answer without times, the signatures of links to files, which hold the time too, and the ID of a settings row
    that Plane makes when it is first read."""
    body = re.sub(r'X-Amz-[^"]*', "", re.sub(TIME, '"time"', body))
    return re.sub(r'"id":"[0-9a-f-]{36}","created_at":"time"', '"id":"new"', body)


@pytest.fixture(scope="module")
def without(canary, clients, calls):
    """Answers as if project A did not exist, and as if the department had no queue."""

    def asked(side):
        outside = {person: client for person, client in clients.items() if person not in ALLOW[f"item_{side}"]}
        project = canary.ids[side].project
        with transaction.atomic():
            Request.objects.system("test").filter(department__queue_project=project).delete()
            Status.objects.filter(department__queue_project=project).delete()
            with changes.automatic():
                Department.objects.filter(queue_project=project).update(queue_project=None)
            Project.all_objects.filter(pk=project).delete()
            found = ask_all(outside, calls)
            transaction.set_rollback(True)
        return found

    return [asked("a"), asked("q")]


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
def test_nobody_can_tell_that_a_request_is_being_written(canary, clients, calls, answers):
    """Not even those who will read it once it is sent."""
    others = {person: client for person, client in clients.items() if person not in ALLOW["request_draft"]}
    # A new grant has another ID each time.
    ours = [call for call in calls if call.route.startswith("api/od/") and call.name != "POST api/od/grants/"]
    with transaction.atomic():
        Request.objects.system("test").get(pk=canary.ids["q"].request_draft).issue.delete(soft=False)
        found = ask_all(others, ours)
        transaction.set_rollback(True)
    different = {
        (person, call.name)
        for (person, call), answer in found.items()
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
