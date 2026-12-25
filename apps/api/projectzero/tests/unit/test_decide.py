# SPDX-License-Identifier: AGPL-3.0-only

"""What each decision does to a request, its steps and everyone who is asked."""

import uuid

import pytest

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.org import changes, teams
from projectzero.req import events, service, types, visibility
from projectzero.req.models import Assignment, Decision, Request, Step
from projectzero.req.service import decide
from projectzero.tests.desk import (  # noqa: F401
    DEPARTMENT_MANAGER,
    REQUESTERS_MANAGER,
    again,
    answers,
    as_if,
    ask_approval,
    asked,
    desk,
    person,
    publish,
    send,
    staff,
    step,
    with_steps,
)
from projectzero.tests.give import ORG, give
from plane.db.models import IssueActivity, User

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("approvals")]


def press(user, request, decision="approve", comment="", number=1):
    return decide.decide(user, asked(user, request, number).id, decision, comment)


def where(request):
    """The status of the request and the state of each step since it was last sent."""
    request = again(request)
    steps = Step.objects.system("test").filter(request=request, cycle=request.cycle).order_by("number")
    return request.status.standard, [step.state for step in steps]


def states(request, number, cycle=1):
    """What became of everyone at this step, by name."""
    there = Assignment.objects.system("test").filter(request=request, step__number=number, step__cycle=cycle)
    return dict(there.values_list("approver__display_name", "state"))


def leave(*users):
    User.objects.filter(id__in=[user.id for user in users]).update(is_active=False)


@pytest.fixture
def two_steps(desk, staff):  # noqa: F811
    """Huda or Adam, then Lina."""
    first = step("one", person(staff["Huda"]), person(staff["Adam"]), rule="any")
    return ask_approval(desk, first, step("two", person(staff["Lina"])))


@pytest.fixture
def heard(monkeypatch):
    """The names of all events from now on. Those that the commands themselves listen to still reach them."""
    names = []
    emit = events.emit
    monkeypatch.setattr(events, "emit", lambda name, *args, **data: (names.append(name), emit(name, *args, **data)))
    return names


class TestApprove:
    @pytest.mark.feature("approvals")
    def test_any_one_is_enough(self, staff, two_steps, heard):  # noqa: F811
        made = press(staff["Huda"], two_steps)
        assert where(two_steps) == ("waiting_for_approval", ["complete", "active"])
        assert states(two_steps, 1) == {"Huda": "decided", "Adam": "superseded"}
        assert states(two_steps, 2) == {"Lina": "waiting"}
        assert heard == ["decided", "step_started"]
        first = Step.objects.system("test").get(id=made.step_id)
        assert first.completed_at >= first.activated_at

        press(staff["Lina"], two_steps, number=2)
        request = again(two_steps)
        assert where(request) == ("open", ["complete", "complete"])
        assert request.opened_at and request.issue.state == request.status.state
        assert heard == ["decided", "step_started", "decided", "opened"]
        history = IssueActivity.objects.filter(issue=request.pk).order_by("created_at")
        assert list(history.values_list("new_value", flat=True)) == ["waiting_for_approval", "open"]

    @pytest.mark.feature("approvals")
    def test_all_have_to(self, desk, staff, heard):  # noqa: F811
        request = ask_approval(desk, step("one", person(staff["Huda"]), person(staff["Adam"])))
        press(staff["Adam"], request)
        assert where(request) == ("waiting_for_approval", ["active"])
        assert states(request, 1) == {"Huda": "waiting", "Adam": "decided"}
        assert heard[-1] == "decided"
        press(staff["Huda"], request)
        assert where(request) == ("open", ["complete"])
        assert states(request, 1) == {"Huda": "decided", "Adam": "decided"}
        assert heard[-2:] == ["decided", "opened"]

    def test_a_person_at_two_steps_decides_at_each(self, desk, staff):  # noqa: F811
        request = ask_approval(desk, *(step(name, person(staff["Huda"])) for name in ("one", "two")))
        press(staff["Huda"], request)
        assert where(request) == ("waiting_for_approval", ["complete", "active"])
        press(staff["Huda"], request, number=2)
        assert where(request) == ("open", ["complete", "complete"])

    @pytest.mark.feature("approvals")
    def test_what_is_kept(self, staff, two_steps):  # noqa: F811
        made = press(staff["Huda"], two_steps, comment="  Within the budget.  ")
        kept = Decision.objects.of(two_steps).get()
        assert (kept.pk, kept.decided_by, kept.on_behalf_of) == (made.pk, staff["Huda"].id, None)
        assert (kept.assignment_id, kept.also_counts_for) == (asked(staff["Huda"], two_steps).id, [])
        assert (kept.decision, kept.comment) == ("approve", "Within the budget.")

        [entry] = AuditEntry.objects.filter(action="request.decided")
        assert (entry.actor_id, entry.target_id, entry.private) == (staff["Huda"].id, str(two_steps.pk), True)
        assert (entry.before, entry.after) == (None, {"decision_id": str(made.pk), "step": 1, "decision": "approve"})
        assert entry.target_ref.startswith("IT-")


class TestEndsAtOnce:
    @pytest.mark.parametrize(
        "decision, status, state",
        [
            pytest.param("reject", "rejected", "rejected", marks=pytest.mark.feature("approvals")),
            pytest.param("send_back", "changes_requested", "sent_back", marks=pytest.mark.feature("approvals")),
        ],
    )
    def test_one_is_enough_with_a_reason(self, desk, staff, heard, decision, status, state):  # noqa: F811
        """Also where everyone would have to approve."""
        steps = step("one", person(staff["Huda"]), person(staff["Adam"])), step("two", person(staff["Lina"]))
        request = ask_approval(desk, *steps)
        heard.clear()
        for comment in ("", " \n "):
            with pytest.raises(Invalid) as refused:
                press(staff["Huda"], request, decision, comment)
            assert refused.value.code == "comment_required"
        assert (heard, Decision.objects.of(request).count()) == ([], 0)
        assert where(request) == ("waiting_for_approval", ["active", "upcoming"])

        press(staff["Huda"], request, decision, "The price is missing.")
        assert where(request) == (status, [state, "cancelled"])
        assert states(request, 1) == {"Huda": "decided", "Adam": "superseded"}
        assert states(request, 2) == {"Lina": "cancelled"}
        assert heard == ["decided", status]
        request = again(request)
        assert (request.opened_at, request.issue.state) == (None, request.status.state)
        [entry] = AuditEntry.objects.filter(action="request.decided")
        assert "price" not in str(vars(entry))

    def test_at_a_later_step(self, staff, two_steps):  # noqa: F811
        press(staff["Adam"], two_steps)
        press(staff["Lina"], two_steps, "reject", "No.", number=2)
        assert where(two_steps) == ("rejected", ["complete", "rejected"])


@pytest.mark.feature("approvals")
class TestSentBack:
    @pytest.fixture
    def request_(self, staff, two_steps):  # noqa: F811
        press(staff["Adam"], two_steps)
        press(staff["Lina"], two_steps, "send_back", "Which model?", number=2)
        return again(two_steps)

    def test_it_begins_again_at_the_first_step(self, desk, staff, request_):  # noqa: F811
        service.save_draft(desk.sara, request_.pk, answers=answers(request_.type, text="T16"))
        sent = decide.resubmit(desk.sara, request_.pk, "k2")
        assert (sent.cycle, sent.idempotency_key) == (2, "k2")
        assert where(request_) == ("waiting_for_approval", ["active", "upcoming"])
        assert states(request_, 1, cycle=2) == {"Huda": "waiting", "Adam": "waiting"}
        assert states(request_, 2, cycle=2) == {"Lina": "upcoming"}
        assert states(request_, 1) == {"Huda": "superseded", "Adam": "decided"}, "the first round stays as it was"
        assert Decision.objects.of(request_).count() == 2
        assert AuditEntry.objects.filter(action="request.submitted").count() == 2

        press(staff["Huda"], request_)
        press(staff["Lina"], request_, number=2)
        assert where(request_) == ("open", ["complete", "complete"])

    def test_by_the_form_and_the_steps_it_was_sent_with(self, desk, staff, request_):  # noqa: F811
        with changes.change(desk.mona, "test") as ch:
            types.save_draft(ch, request_.type, with_steps(step("new", person(desk.omar))))
            types.publish(ch, request_.type)
            types.retire(ch, request_.type)
        decide.resubmit(desk.sara, request_.pk)
        assert again(request_).type_version == request_.type_version
        assert states(request_, 1, cycle=2) == {"Huda": "waiting", "Adam": "waiting"}

    def test_the_answers_are_checked_again(self, desk, request_):  # noqa: F811
        service.save_draft(desk.sara, request_.pk, title=" ", answers=answers(request_.type, text=""))
        with pytest.raises(Invalid) as refused:
            decide.resubmit(desk.sara, request_.pk)
        assert set(refused.value.details["fields"].values()) == {"required"}
        assert len(refused.value.details["fields"]) == 2
        assert where(request_)[0] == "changes_requested"

    def test_only_by_who_sent_it(self, desk, staff, request_):  # noqa: F811
        """Those who may read it neither change it nor send it."""
        for reader in (staff["Adam"], staff["Lina"], desk.mona):
            for change in (decide.resubmit, service.save_draft):
                with pytest.raises(Conflict):
                    change(reader, request_.pk)
        with pytest.raises(NotFound):
            decide.resubmit(desk.omar, request_.pk)

    @pytest.mark.parametrize("decision", [None, "approve", "reject"])
    def test_not_unless_it_was_sent_back(self, desk, staff, two_steps, decision):  # noqa: F811
        if decision:
            press(staff["Adam"], two_steps, decision, "Because.")
        for change, code in ((decide.resubmit, "not_sent_back"), (service.save_draft, "not_editable")):
            with pytest.raises(Conflict) as refused:
                change(desk.sara, two_steps.pk)
            assert refused.value.code == code

    def test_or_cancelled(self, desk, staff, request_):  # noqa: F811
        service.cancel(desk.sara, request_.pk)
        with pytest.raises(Conflict):
            decide.resubmit(desk.sara, request_.pk)
        assert where(request_) == ("cancelled", ["complete", "sent_back"])


class TestCancelled:
    def test_nobody_is_asked_any_more(self, desk, staff, two_steps):  # noqa: F811
        service.cancel(desk.sara, two_steps.pk)
        assert where(two_steps) == ("cancelled", ["cancelled", "cancelled"])
        assert states(two_steps, 1) == {"Huda": "cancelled", "Adam": "cancelled"}
        assert states(two_steps, 2) == {"Lina": "cancelled"}
        assert visibility.lines(staff["Huda"].id, two_steps) == set()
        with pytest.raises(Conflict) as refused:
            press(staff["Huda"], two_steps)
        assert refused.value.code == "no_longer_asked"
        with pytest.raises(NotFound):
            press(staff["Lina"], two_steps, number=2)

    def test_who_decided_before_keeps_reading_it(self, desk, staff, two_steps):  # noqa: F811
        press(staff["Huda"], two_steps)
        service.cancel(desk.sara, two_steps.pk)
        assert states(two_steps, 1) == {"Huda": "decided", "Adam": "superseded"}
        for name, lines in {"Huda": {"approver"}, "Adam": {"approver"}, "Lina": set()}.items():
            assert visibility.lines(staff[name].id, two_steps) == lines

    def test_when_nobody_could_decide(self, desk, staff):  # noqa: F811
        form = with_steps(step("one", person(staff["Huda"])))
        type = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])
        leave(staff["Huda"], desk.mona)
        request = send(desk.sara, type)
        assert request.blocked
        service.cancel(desk.sara, request.pk)
        assert (again(request).blocked, where(request)) == (False, ("cancelled", ["cancelled"]))


@pytest.mark.feature("approvals")
class TestTheNextStep:
    @pytest.fixture
    def request_(self, desk, staff):  # noqa: F811
        later = step("two", person(staff["Lina"]), person(staff["Adam"]))
        return ask_approval(desk, step("one", person(staff["Huda"])), later)

    def test_whoever_left_meanwhile_is_not_asked(self, staff, request_):  # noqa: F811
        leave(staff["Lina"])
        press(staff["Huda"], request_)
        assert states(request_, 2) == {"Lina": "removed", "Adam": "waiting"}
        press(staff["Adam"], request_, number=2)
        assert where(request_) == ("open", ["complete", "complete"])

    @pytest.mark.feature("approvals")
    def test_nobody_is_left(self, desk, staff, request_):  # noqa: F811
        """The managers of the department decide, and one of them is enough."""
        give(desk.omar, "manager", {"department": desk.it.id})
        leave(staff["Lina"], staff["Adam"])
        press(staff["Huda"], request_)
        assert states(request_, 2) == {"Lina": "removed", "Adam": "removed", "Mona": "waiting", "Omar": "waiting"}
        later = Step.objects.of(request_).get(number=2)
        assert (later.flagged_fallback, later.rule) == (True, "any")
        press(desk.mona, request_, number=2)
        assert where(request_) == ("open", ["complete", "complete"])

    @pytest.mark.feature("approvals")
    def test_nobody_at_all(self, desk, staff, request_, heard):  # noqa: F811
        """It is never open without a decision."""
        leave(staff["Lina"], staff["Adam"], desk.mona)
        heard.clear()
        press(staff["Huda"], request_)
        assert heard == ["decided", "step_blocked"]
        assert where(request_) == ("waiting_for_approval", ["complete", "active"])
        request = again(request_)
        assert (request.blocked, request.opened_at) == (True, None)


class TestRefused:
    def refuse(self, kind, user, assignment_id):
        with pytest.raises(kind) as refused:
            decide.decide(user, assignment_id, "approve")
        return refused.value

    @pytest.mark.feature("approvals")
    def test_a_second_decision(self, staff, two_steps):  # noqa: F811
        """By the same person or by another one. Both are told who was first."""
        made = press(staff["Huda"], two_steps)
        for name in ("Huda", "Adam"):
            error = self.refuse(Conflict, staff[name], asked(staff[name], two_steps).id)
            assert (error.code, error.status) == ("already_decided", 409)
            assert error.details == {"by": {"id": staff["Huda"].id, "display_name": "Huda"}, "at": made.decided_at}
        assert Decision.objects.of(two_steps).count() == 1
        assert AuditEntry.objects.filter(action="request.decided").count() == 1

    @pytest.mark.feature("notifications")
    def test_what_one_is_not_asked(self, desk, staff, two_steps):  # noqa: F811
        """It does not matter why. Lina must not learn that her turn will come."""
        for user, theirs in (
            (staff["Lina"], asked(staff["Lina"], two_steps, 2).id),
            (staff["Lina"], asked(staff["Huda"], two_steps).id),
            (desk.mona, asked(staff["Huda"], two_steps).id),
            (staff["Huda"], uuid.uuid4()),
        ):
            assert self.refuse(NotFound, user, theirs).details == {}
        assert where(two_steps) == ("waiting_for_approval", ["active", "upcoming"])

    @pytest.mark.feature("approvals")
    def test_their_own_request(self, desk, staff, two_steps):  # noqa: F811
        """Even if a row said that they are asked, which no command writes."""
        mine = asked(staff["Huda"], two_steps)
        for columns in ({"requester": staff["Huda"]}, {"requester": desk.sara, "submitted_by": staff["Huda"]}):
            as_if(two_steps, **columns)
            assert self.refuse(Refused, staff["Huda"], mine.id).code == "own_request"
        assert where(two_steps) == ("waiting_for_approval", ["active", "upcoming"])


@pytest.mark.feature("approvals")
def test_nobody_decides_on_their_own_request_whatever_they_are(desk, staff):  # noqa: F811
    """Sara is an org admin, manages the department, is in the approving team and is named herself."""
    give(desk.sara, "admin", ORG)
    give(desk.sara, "manager", {"department": desk.it.id})
    with changes.change(desk.mona, "test") as ch:
        team = teams.create(ch, name_en="Finance approvers")
        for user in (desk.sara, staff["Huda"]):
            teams.add_member(ch, team, user)
    lines = [{"kind": "team", "id": str(team.id)}, DEPARTMENT_MANAGER, REQUESTERS_MANAGER, person(desk.sara)]
    request = ask_approval(desk, *(step(str(number), line, rule="any") for number, line in enumerate(lines)))
    assert not Assignment.objects.system("test").filter(approver=desk.sara).exists()
    for number, name in enumerate(("Huda", "Mona", "Lina", "Lina"), 1):
        assert where(request)[0] == "waiting_for_approval"
        for other in Assignment.objects.system("test").filter(request=request):
            with pytest.raises(NotFound):
                decide.decide(desk.sara, other.id, "approve")
        press(User.objects.get(display_name=name), request, number=number)
    assert where(request) == ("open", ["complete"] * 4)
    assert Request.objects.visible_to(desk.sara.id).get(pk=request.pk).opened_at
