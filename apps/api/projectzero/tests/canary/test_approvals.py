# SPDX-License-Identifier: AGPL-3.0-only

"""The sweep asks while the request with steps waits for `approver`. Here the same is asked after the first decision."""

from functools import partial

import pytest

from projectzero.req.service import decide
from projectzero.tests.canary.allow import ALLOW, NAMED_THERE
from projectzero.tests.canary.sweep import leaks
from projectzero.tests.canary.test_totals import steady

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("notifications")]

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
            (call.route.startswith("api/pz/") and call.name != "POST api/pz/grants/") or "/notifications/" in call.route
        ),
    )


def test_only_the_next_approver_learns_of_the_request(canary, afterwards):
    found = leaks(canary, afterwards)
    fields = set().union(*(found.pop(place) for place in list(found) if place[0] == NEXT))
    # The request, and the name of its type.
    assert fields and all(field.startswith(("request_waiting: ", "type_with_steps: ")) for field in fields)
    assert {place: fields for place, fields in found.items() if place not in NAMED_THERE} == {}


def test_who_reads_the_comment(afterwards):
    readers = {person for (person, _), answer in afterwards.items() if "CANARY-of-the-decision" in answer.body}
    # Whoever stood in had it only while it waited for them.
    assert readers == ALLOW["request_waiting"] - {"stand_in"} | {NEXT}


def test_nobody_else_can_tell_that_somebody_decided(answers, afterwards):
    """Besides those who read the audit log. There it is one line more, which hides who it was."""
    others = {call for call in afterwards if call[0] not in ALLOW["request_waiting"] | {NEXT}}
    different = {
        (person, call.name)
        for person, call in others
        if (answers[person, call].status, steady(answers[person, call].body, call))
        != (afterwards[person, call].status, steady(afterwards[person, call].body, call))
    }
    readers = ("org_admin_no_other_grant", "member_of_both_projects")
    assert different == {(person, f"GET api/pz/audit/{more}") for person in readers for more in ("", "export/")}


def test_whoever_stood_in_reads_it_no_more(canary, afterwards):
    answers = {place: answer for place, answer in afterwards.items() if place[0] == "stand_in"}
    assert answers
    shown = "".join(answer.body for answer in answers.values())
    assert not [marker for marker, key in canary.markers.items() if key == "request_waiting" and marker in shown]


def _hand_over(request_id):
    from django.utils import timezone

    from projectzero.req import jobs
    from projectzero.req.models import Step

    Step.objects.system("test").filter(request_id=request_id, number=1).update(escalate_at=timezone.now())
    jobs.check_step_targets()


@pytest.mark.feature("approvals")
def test_the_alternative_only_sees_the_request_after_hand_over(canary, ask_all):
    def read(when=None):
        answers = ask_all(
            people=[NEXT],
            change=when,
            only=lambda person, call: (
                call.method == "GET" and (call.route.startswith("api/pz/") or "/notifications/" in call.route)
            ),
        )
        return set().union(*leaks(canary, answers).values())

    assert not read()
    visible = read(partial(_hand_over, canary.ids["q"].request_waiting))
    assert visible and all(field.startswith(("request_waiting: ", "type_with_steps: ")) for field in visible)
