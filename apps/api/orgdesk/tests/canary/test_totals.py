# SPDX-License-Identifier: AGPL-3.0-only

"""A marker cannot show that a total is wrong. So every answer is compared with the answer the same person would get
if the project they cannot open did not exist. Any difference tells them something: a count, an ID, a status."""

import re
from collections import defaultdict

import pytest
from django.db import transaction

from orgdesk.tests.canary.allow import ALLOW, KNOWN
from orgdesk.tests.canary.calls import COUNT_ROUTES
from orgdesk.tests.canary.sweep import ask_all
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("NFR-03")]


TIME = r'"\d{4}-\d\d-\d\dT[^"]*"'


def steady(body):
    """The answer without times, and without the ID of a settings row that Plane makes when it is first read."""
    body = re.sub(TIME, '"time"', body)
    return re.sub(r'"id":"[0-9a-f-]{36}","created_at":"time"', '"id":"new"', body)


@pytest.fixture(scope="module")
def without_project_a(canary, clients, calls):
    outside = {person: client for person, client in clients.items() if person not in ALLOW["item_a"]}
    with transaction.atomic():
        Project.all_objects.filter(pk=canary.project_a.pk).delete()
        yield ask_all(outside, calls)
        transaction.set_rollback(True)


def test_no_answer_depends_on_a_project_the_person_cannot_open(answers, without_project_a):
    different = defaultdict(list)
    for (person, call), answer in without_project_a.items():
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
