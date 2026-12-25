# SPDX-License-Identifier: AGPL-3.0-only

"""Two people press at the same moment, each in a connection of their own."""

from threading import Thread

import pytest
from django.db import connection

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import PzError
from projectzero.req import service
from projectzero.req.models import Assignment, Decision, Step
from projectzero.req.service import decide, lifecycle
from projectzero.tests.desk import again, ask_approval, asked, desk, person, staff, step  # noqa: F401
from plane.db.models import IssueActivity

pytestmark = [pytest.mark.unit, pytest.mark.django_db(transaction=True), pytest.mark.feature("approvals")]


def approve(user, request, decision="approve", comment=""):
    assignment_id = asked(user, request).id
    return lambda: decide.decide(user, assignment_id, decision, comment).decision


def cancel(user, request):
    return lambda: service.cancel(user, request.pk).status.standard


def at_once(request, *presses):
    """What each got. All of them have begun and wait for the same request, in this order."""
    outcome = {}

    def run(number, press):
        try:
            outcome[number] = press()
        except PzError as error:
            outcome[number] = error.code, error.details.get("by", {}).get("display_name")
        finally:
            connection.close()

    threads = [Thread(target=run, args=each) for each in enumerate(presses)]
    with service.locked(request.pk, request.requester_id):
        for thread in threads:
            thread.start()
            thread.join(0.5)
            assert thread.is_alive(), "it did not wait"
    for thread in threads:
        thread.join(20)
    return [outcome[number] for number in range(len(presses))]


def counts(request):
    """How many decisions there are, in the table and in the audit log."""
    return Decision.objects.of(request).count(), AuditEntry.objects.filter(action="request.decided").count()


def became(request):
    return [*Step.objects.of(request).order_by("number").values_list("state", flat=True)]


@pytest.mark.parametrize("second", ["approve", "reject"])
def test_two_approvers_where_any_one_decides(desk, staff, second):  # noqa: F811
    huda, adam = staff["Huda"], staff["Adam"]
    request = ask_approval(
        desk, step("one", person(huda), person(adam), rule="any"), step("two", person(staff["Lina"]))
    )
    outcome = at_once(request, approve(huda, request), approve(adam, request, second, "Because."))
    assert outcome == ["approve", ("already_decided", "Huda")]
    assert counts(request) == (1, 1)
    assert (again(request).status.standard, became(request)) == ("waiting_for_approval", ["complete", "active"])
    assert [one.state for one in Assignment.objects.of(request).filter(step__number=2)] == ["waiting"]


def test_two_approvers_where_all_have_to(desk, staff):  # noqa: F811
    """Each of them sees what the other did, so the request does not wait for good, and is opened once."""
    huda, adam = staff["Huda"], staff["Adam"]
    request = ask_approval(desk, step("one", person(huda), person(adam)))
    assert at_once(request, approve(huda, request), approve(adam, request)) == ["approve", "approve"]
    assert counts(request) == (2, 2)
    assert (again(request).status.standard, became(request)) == ("open", ["complete"])
    assert IssueActivity.objects.filter(issue=request.pk, new_value="open").count() == 1


def test_one_rejects_while_the_other_approves(desk, staff):  # noqa: F811
    huda, adam = staff["Huda"], staff["Adam"]
    request = ask_approval(desk, step("one", person(huda), person(adam)))
    outcome = at_once(request, approve(huda, request, "reject", "No."), approve(adam, request))
    assert outcome == ["reject", ("already_decided", "Huda")]
    assert (again(request).status.standard, counts(request)) == ("rejected", (1, 1))


def test_one_person_presses_twice(desk, staff):  # noqa: F811
    request = ask_approval(desk, *(step(name, person(staff["Huda"])) for name in ("one", "two")))
    press = approve(staff["Huda"], request)
    assert at_once(request, press, press) == ["approve", ("already_decided", "Huda")]
    assert (counts(request), became(request)) == ((1, 1), ["complete", "active"]), "not the second step too"


def test_the_requester_cancels_while_somebody_decides(desk, staff):  # noqa: F811
    huda = staff["Huda"]
    request = ask_approval(desk, step("one", person(huda)))
    assert at_once(request, cancel(desk.sara, request), approve(huda, request)) == [
        "cancelled",
        ("no_longer_asked", None),
    ]
    assert (again(request).opened_at, counts(request)) == (None, (0, 0))

    request = ask_approval(desk, step("one", person(huda)))
    assert at_once(request, approve(huda, request), cancel(desk.sara, request)) == ["approve", "cancelled"]
    assert (again(request).status.standard, counts(request)) == ("cancelled", (1, 1))


@pytest.mark.feature("approvals")
def test_sent_again_twice(desk, staff):  # noqa: F811
    """One press of the button gives one round of approval."""
    huda = staff["Huda"]
    request = ask_approval(desk, step("one", person(huda)))
    approve(huda, request, "send_back", "Which model?")()

    def again_with(key):
        return lambda: decide.resubmit(desk.sara, request.pk, key).cycle

    assert at_once(request, again_with("k2"), again_with("k2"), again_with("k3")) == [2, 2, ("not_sent_back", None)]
    assert Step.objects.of(request).count() == 2


@pytest.mark.feature("approvals")
def test_a_manager_hands_it_out_while_somebody_decides(desk, staff):  # noqa: F811
    """The commands of the work wait for the same lock, and nobody works on what is not approved."""
    huda = staff["Huda"]

    def hand_out(request):
        return lambda: lifecycle.assign(desk.mona, request.pk, desk.omar.id).status.standard

    request = ask_approval(desk, step("one", person(huda)))
    assert at_once(request, hand_out(request), approve(huda, request)) == [("not_open", None), "approve"]
    assert again(request).status.standard == "open"

    request = ask_approval(desk, step("one", person(huda)))
    assert at_once(request, approve(huda, request), hand_out(request)) == ["approve", "in_progress"]
    assert (counts(request)[0], became(request)) == (1, ["complete"])
