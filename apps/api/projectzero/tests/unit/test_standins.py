# SPDX-License-Identifier: AGPL-3.0-only

"""Who decides for an approver on leave, and what they may open because of it."""

from contextlib import contextmanager
from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.core.errors import Conflict
from projectzero.org import changes, people
from projectzero.org.models import Leave
from projectzero.req import approval_rows, audience, jobs, service, standins, visibility
from projectzero.req.models import Assignment, Decision
from projectzero.req.service import comments, decide
from projectzero.tests.desk import (  # noqa: F401
    again,
    ask_approval,
    asked,
    caller,
    come_back,
    desk,
    go_on_leave,
    person,
    refusal,
    staff,
    step,
)
from projectzero.tests.give import ORG, give
from projectzero.tests.unit.test_decide import press, states, where
from plane.db.models import Notification, User

pytestmark = [
    pytest.mark.unit,
    pytest.mark.django_db,
    pytest.mark.feature("approvals"),
    pytest.mark.feature("access"),
]


def stands_in(user, request, number=1):
    """By name, for this approver."""
    chosen = asked(user, request, number).stand_in
    return chosen and chosen.display_name


def titles(user):
    return list(Notification.objects.filter(receiver=user).order_by("created_at").values_list("title", flat=True))


@pytest.fixture
def nour(make_user):
    """Somebody who has nothing to do with any request."""
    return make_user("nour@example.com", display_name="Nour")


@pytest.fixture
def request_(desk, staff):  # noqa: F811
    """Huda decides first, and then Adam."""
    return ask_approval(desk, step("one", person(staff["Huda"])), step("two", person(staff["Adam"])))


class TestWhatItOpens:
    def test_only_what_waits_for_whoever_is_away_and_only_as_long(self, desk, staff, nour, request_):  # noqa: F811
        """Nothing before the leave, nothing of a step that comes later and nothing after it."""
        huda, adam = staff["Huda"], staff["Adam"]
        assert visibility.lines(nour.id, request_) == set()
        go_on_leave(adam, nour)
        assert (stands_in(adam, request_, 2), visibility.lines(nour.id, request_)) == (None, set())
        assert (titles(nour), approval_rows.waiting(nour.id).count()) == ([], 0)
        go_on_leave(huda, nour, days=(1, 3))
        assert visibility.lines(nour.id, request_) == set()
        go_on_leave(huda, nour)
        assert visibility.lines(nour.id, request_) == {"stand_in"}
        assert "Huda" in titles(nour)[0]
        come_back(huda)
        assert visibility.lines(nour.id, request_) == set()
        assert (titles(nour), approval_rows.waiting(nour.id).count()) == ([], 0)
        assert refusal(caller(nour)("GET", f"requests/{request_.pk}/")) == (404, "not_found")

    def test_not_after_the_approver_decided(self, staff, nour, request_):  # noqa: F811
        go_on_leave(staff["Huda"], nour)
        press(staff["Huda"], request_)
        assert visibility.lines(nour.id, request_) == set()
        assert titles(nour) == []
        with pytest.raises(decide.Conflict) as refused:
            press_for(nour, staff["Huda"], request_)
        assert refused.value.code == "no_longer_asked"

    def test_what_they_decided_stays_open_to_them(self, desk, staff, nour, request_):  # noqa: F811
        go_on_leave(staff["Huda"], nour)
        press_for(nour, staff["Huda"], request_)
        come_back(staff["Huda"])
        assert visibility.lines(nour.id, request_) == {"stand_in"}
        assert approval_rows.decided(nour.id).count() == 1

    def test_not_after_it_was_cancelled(self, desk, staff, nour, request_):  # noqa: F811
        go_on_leave(staff["Huda"], nour)
        service.cancel(desk.sara, request_.pk)
        assert visibility.lines(nour.id, request_) == set()
        assert titles(nour) == []

    def test_nothing_else_of_whoever_is_away(self, desk, staff, nour):  # noqa: F811
        """Not what they asked for, and not what they decided before."""
        old = ask_approval(desk, step("one", person(staff["Huda"])))
        press(staff["Huda"], old)
        go_on_leave(staff["Huda"], nour)
        assert visibility.lines(nour.id, old) == set()
        go_on_leave(desk.sara, nour)
        assert visibility.lines(nour.id, old) == set()

    def test_everybody_who_may_open_it_is_told_apart_the_same_way(self, desk, staff, nour, request_):  # noqa: F811
        """`audience` answers for a request what `visibility` answers for a person."""

        def same():
            everybody = User.objects.values_list("id", flat=True)
            return audience.of(again(request_)) == {id for id in everybody if visibility.lines(id, request_)}

        go_on_leave(staff["Huda"], nour)
        assert nour.id in audience.of(request_) and same()
        press(staff["Huda"], request_)
        assert nour.id not in audience.of(request_) and same()

    def test_no_private_note(self, desk, staff, nour, request_):  # noqa: F811
        """Whoever does the work reads them, unless they are asked to approve, also for somebody else."""
        give(nour, "resolver", {"type": request_.type_id})
        note = comments.add(desk.mona, request_.pk, "<p>Ask the shop</p>", True)
        go_on_leave(staff["Huda"], nour)
        press(staff["Huda"], request_)
        press(staff["Adam"], request_, number=2)
        assert "resolver" in visibility.lines(nour.id, request_)
        assert note not in comments.list(nour.id, again(request_))
        assert nour.id not in audience.of(again(request_), private=True)


def press_for(user, approver, request, decision="approve", comment="", number=1):
    return decide.decide(user, asked(approver, request, number).id, decision, comment)


class TestWhoItIs:
    def test_the_manager_then_the_managers_of_the_department(self, desk, staff, nour, request_):  # noqa: F811
        """Never the requester, never somebody who is away, and never an org admin who is none of these."""
        huda, lina = staff["Huda"], staff["Lina"]
        give(nour, "admin", ORG)
        go_on_leave(huda, desk.sara)
        assert stands_in(huda, request_) == "Mona", "Sara asked for it, and Huda has no manager"
        with changes.change(desk.mona) as ch:
            people.set_manager(ch, huda.pz_person, lina)
        assert stands_in(huda, request_) == "Lina"
        go_on_leave(lina, desk.omar)
        assert stands_in(huda, request_) == "Mona", "not the stand-in of a stand-in"
        go_on_leave(desk.mona)
        assert stands_in(huda, request_) is None
        press(huda, request_)
        assert where(request_)[1][0] == "complete"

    def test_not_somebody_who_left(self, desk, staff, nour, request_):  # noqa: F811
        go_on_leave(staff["Huda"], nour)
        User.objects.filter(id=nour.id).update(is_active=False)
        jobs.replace_departed(nour.id)
        assert stands_in(staff["Huda"], request_) == "Mona"

    def test_the_clock_starts_and_ends_it(self, desk, staff, nour, request_):  # noqa: F811
        """A leave that nobody touches on the day it begins."""
        go_on_leave(staff["Huda"], nour, days=(1, 3))
        with changes.automatic():
            Leave.objects.update(starts_on=timezone.now().date() - timedelta(days=1))
        standins.refresh_all()
        assert stands_in(staff["Huda"], request_) == "Nour"
        with changes.automatic():
            Leave.objects.update(starts_on="2026-01-01", ends_on=timezone.now().date() - timedelta(days=2))
        jobs.check_step_targets()
        assert stands_in(staff["Huda"], request_) is None

    def test_a_step_that_begins_during_the_leave(self, staff, nour, request_):  # noqa: F811
        go_on_leave(staff["Adam"], nour)
        press(staff["Huda"], request_)
        assert stands_in(staff["Adam"], request_, 2) == "Nour"
        assert len(titles(nour)) == 1


class TestDeciding:
    def test_the_record_says_for_whom(self, staff, nour, request_):  # noqa: F811
        huda = staff["Huda"]
        go_on_leave(huda, nour)
        [row] = caller(nour)("GET", "me/approvals/").json()["results"]
        until = str(Leave.objects.get().ends_on)
        assert row["pz"]["assignment"]["for"] == {"id": str(huda.id), "display_name": "Huda", "until": until}
        shown = caller(nour)("GET", f"requests/{request_.pk}/").json()["pz"]
        assert shown["my_assignment"]["for"]["display_name"] == "Huda"
        assert "decide" in shown["actions"]
        [line] = [line for group in shown["readers"]["groups"] for line in group["items"] if line["label"] == "Nour"]
        assert (line["as"], line["steps"]) == ("stand_in", [1])
        assert [one["stand_in"] for one in shown["route"][1]["approvers"]] == [
            {"id": str(nour.id), "display_name": "Nour"}
        ]

        body = {"decision": "approve"}
        assert caller(nour)("POST", f"approvals/{row['pz']['assignment']['id']}/decide/", body).status_code == 200
        [made] = Decision.objects.of(request_)
        assert (made.decided_by, made.on_behalf_of) == (nour.id, huda.id)
        shown = caller(staff["Adam"])("GET", f"requests/{request_.pk}/").json()["pz"]
        [decision] = shown["route"][1]["decisions"]
        assert (decision["by"]["display_name"], decision["for"]["display_name"]) == ("Nour", "Huda")
        [past] = caller(nour)("GET", "me/approvals/?decided=1").json()["results"]
        assert past["pz"]["assignment"]["for"]["display_name"] == "Huda"
        assert visibility.lines(huda.id, request_) == {"approver"}, "whoever was away reads what was decided"

    def test_once_for_all_of_them_where_everybody_must_approve(self, desk, staff, nour):  # noqa: F811
        """Nour is asked too, and stands in for two others. Lina has to decide for herself."""
        asks = [person(user) for user in (staff["Huda"], staff["Adam"], staff["Lina"], nour)]
        request = ask_approval(desk, step("one", *asks))
        go_on_leave(staff["Huda"], nour)
        go_on_leave(staff["Adam"], nour)
        assert approval_rows.waiting(nour.id).count() == 1
        press_for(nour, staff["Huda"], request)
        [made] = Decision.objects.of(request)
        assert (made.on_behalf_of, made.assignment_id) == (None, asked(nour, request).id)
        assert set(made.also_counts_for) == {str(staff[name].id) for name in ("Huda", "Adam")}
        assert states(request, 1) == {"Huda": "decided", "Adam": "decided", "Lina": "waiting", "Nour": "decided"}
        [_, shown, *_] = caller(desk.sara)("GET", f"requests/{request.pk}/").json()["pz"]["route"]
        assert shown["progress"] == {"approved": 3, "of": 4}
        assert {one["display_name"] for one in shown["decisions"][0]["also_counts_for"]} == {"Huda", "Adam"}
        press(staff["Lina"], request)
        assert where(request) == ("open", ["complete"])

    def test_nobody_else(self, desk, staff, nour, request_):  # noqa: F811
        """Also not whoever was chosen for a leave that has not begun."""
        go_on_leave(staff["Huda"], nour, days=(1, 3))
        with pytest.raises(decide.NotFound):
            press_for(nour, staff["Huda"], request_)


def test_the_approver_comes_back_while_the_stand_in_decides(desk, staff, request_, monkeypatch):  # noqa: F811
    """Mona manages the department, so she can still open the request when it is no longer hers to decide."""
    huda = staff["Huda"]
    go_on_leave(huda, desk.mona)
    waits, locked = asked(huda, request_), decide.locked

    @contextmanager
    def after_the_leave(request_id, user_id):
        come_back(huda)
        with locked(request_id, user_id) as request:
            yield request

    monkeypatch.setattr(decide, "locked", after_the_leave)
    with pytest.raises(Conflict) as refused:
        decide.decide(desk.mona, waits.pk, "approve")
    assert refused.value.code == "no_longer_asked"
    assert not Decision.objects.system("test").exists()


def test_nothing_is_written_while_nobody_is_away(desk, request_, django_assert_max_num_queries):  # noqa: F811
    before = list(Assignment.objects.system("test").values_list("updated_at", flat=True).order_by("id"))
    with django_assert_max_num_queries(2):
        standins.refresh_all()
    assert before == list(Assignment.objects.system("test").values_list("updated_at", flat=True).order_by("id"))


def test_who_stands_in_is_no_secret_to_the_requester(desk, staff, nour, request_):  # noqa: F811
    go_on_leave(staff["Huda"], nour)
    groups = caller(desk.sara)("GET", f"requests/{request_.pk}/").json()["pz"]["readers"]["groups"]
    [asked_] = [group for group in groups if group["kind"] == "approvers"]
    assert [(line["label"], line["as"]) for line in asked_["items"]] == [
        ("Adam", None),
        ("Huda", None),
        ("Nour", "stand_in"),
    ]
