# SPDX-License-Identifier: AGPL-3.0-only

"""The sweep asks while the request with steps waits for `approver`. Here the same is asked after the first decision."""

from functools import partial

import pytest

from orgdesk.req.service import decide
from orgdesk.tests.canary.allow import ALLOW, NAMED_THERE
from orgdesk.tests.canary.sweep import leaks
from orgdesk.tests.canary.test_totals import steady

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-14.1")]

NEXT = "approver_of_later_step"


def _approve(user, assignment_id):
    decide.decide(user, assignment_id, "approve", "CANARY-of-the-decision")


@pytest.fixture(scope="module")
def afterwards(canary, ask_all):
    """What every kind of person gets from our addresses, and from Plane's for notices, once `approver` has approved."""
    return ask_all(
        change=partial(_approve, canary.people["approver"], canary.ids["q"].assignment),
        # A new grant has another ID each time.
        only=lambda person, call: (
            (call.route.startswith("api/od/") and call.name != "POST api/od/grants/") or "/notifications/" in call.route
        ),
    )


def test_only_the_next_approver_learns_of_the_request(canary, afterwards):
    found = leaks(canary, afterwards)
    fields = set().union(*(found.pop(place) for place in list(found) if place[0] == NEXT))
    # The request, and the name of its type.
    assert fields and all(field.startswith(("request_waiting: ", "type_with_steps: ")) for field in fields)
    assert {place for place in found if place not in NAMED_THERE} == set()


def test_who_reads_the_comment(afterwards):
    readers = {person for (person, _), answer in afterwards.items() if "CANARY-of-the-decision" in answer.body}
    assert readers == ALLOW["request_waiting"] | {NEXT}


def test_nobody_else_can_tell_that_somebody_decided(answers, afterwards):
    """Besides those who read the audit log. There it is one line more, which hides who it was."""
    others = {call for call in afterwards if call[0] not in ALLOW["request_waiting"] | {NEXT}}
    different = {
        (person, call.name)
        for person, call in others
        if (answers[person, call].status, steady(answers[person, call].body))
        != (afterwards[person, call].status, steady(afterwards[person, call].body))
    }
    readers = ("org_admin_no_other_grant", "member_of_both_projects")
    assert different == {(person, f"GET api/od/audit/{more}") for person in readers for more in ("", "export/")}
