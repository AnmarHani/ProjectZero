# SPDX-License-Identifier: AGPL-3.0-only

from datetime import timedelta
from importlib import import_module

import pytest
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.job_models import Job
from projectzero.org import changes, departments
from projectzero.req import events, queues
from projectzero.req.content import assignee
from projectzero.req.models import Request, Status
from projectzero.req.service import lifecycle
from projectzero.tests.desk import as_if, desk, person, send, set_people  # noqa: F401
from projectzero.tests.give import give
from plane.db.models import Issue, IssueActivity, IssueAssignee, Notification

pytestmark = [pytest.mark.unit, pytest.mark.django_db]

STATUSES = Status.Standard.values


@pytest.fixture
def nour(desk, make_user):  # noqa: F811
    """Resolves the same type as Omar."""
    nour = make_user("nour@example.com", display_name="Nour")
    give(nour, "resolver", {"department": desk.it.id})
    resolvers(desk, desk.omar, nour)
    return nour


@pytest.fixture
def sent(desk):  # noqa: F811
    return send(desk.sara, desk.laptop)


@pytest.fixture
def heard(monkeypatch):
    """The events, in order, with what they carry."""
    found = []
    monkeypatch.setattr(events, "_handlers", type(events._handlers)(list))
    names = "opened taken released assigned priority_changed status_changed resolved reopened closed cancelled".split()
    for name in names:
        events.on(name)(lambda request, actor, name=name, **data: found.append((name, actor, data)))
    return found


def resolvers(desk, *users):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, resolvers=[person(user) for user in users])


def now(request):
    """Its status and who has it, as they are saved."""
    found = Request.objects.system("test").get(pk=request.pk)
    assert found.status.state == Issue.objects.get(id=request.pk).state, "the same in Plane"
    return found.status.standard, assignee.of(found)


def in_status(desk, request, standard):  # noqa: F811
    return as_if(request, status=queues.status(desk.it.id, standard))


def refused(command, *args):
    with pytest.raises((Conflict, Refused, NotFound)) as error:
        command(*args)
    return error.value.code


@pytest.mark.feature("approvals")
def test_every_move_by_hand(desk, sent):  # noqa: F811
    """The only place that changes a status by hand, for everyone: into an approval status or out of one, never."""
    working = {"open", "in_progress", "waiting_for_requester", "resolved"}
    allowed = set()
    for before in STATUSES:
        for after in STATUSES:
            in_status(desk, sent, before)
            try:
                moved = lifecycle.transition(desk.mona, sent.pk, after)
            except Conflict as error:
                assert (error.code, error.status) == ("not_a_working_status", 409)
                assert Request.objects.system("test").get(pk=sent.pk).status.standard == before
            else:
                assert moved.status.standard == after
                allowed.add((before, after))
    assert allowed == {(before, after) for before in working for after in working}


@pytest.mark.feature("approvals")
@pytest.mark.parametrize("standard", STATUSES)
def test_no_other_command_gets_around_that(desk, sent, standard):  # noqa: F811
    """In a status that is not for work, nothing changes it but the requester's answer to a resolved request."""
    request = in_status(desk, sent, standard)
    if standard not in {"open", "in_progress", "waiting_for_requester"}:
        for command, *args in (
            (lifecycle.take, desk.omar, sent.pk),
            (lifecycle.assign, desk.mona, sent.pk, desk.omar.id),
            (lifecycle.assign, desk.mona, sent.pk, None),
            (lifecycle.set_priority, desk.mona, sent.pk, "high"),
        ):
            assert refused(command, *args) == "not_open"
        assignee.set(request, desk.omar, None)
        assert refused(lifecycle.take, desk.omar, sent.pk) == "not_open"
        assert refused(lifecycle.release, desk.omar, sent.pk) == "not_open"
    if standard != "resolved":
        assert refused(lifecycle.confirm, desk.sara, sent.pk) == "not_resolved"
        assert refused(lifecycle.reopen, desk.sara, sent.pk) == "not_resolved"
    assert Request.objects.system("test").get(pk=sent.pk).status.standard == standard


@pytest.mark.feature("queue")
class TestWhoHasIt:
    def test_take(self, desk, sent, nour, heard):  # noqa: F811
        lifecycle.take(desk.omar, sent.pk)
        assert now(sent) == ("in_progress", desk.omar)
        assert heard == [("taken", desk.omar, {})]
        with pytest.raises(Conflict) as error:
            lifecycle.take(nour, sent.pk)
        assert (error.value.code, error.value.details) == ("already_taken", {"by": "Omar"})
        lifecycle.take(desk.omar, sent.pk)
        assert len(heard) == 1, "he pressed twice"

    def test_release(self, desk, sent, nour, heard):  # noqa: F811
        assert refused(lifecycle.release, desk.omar, sent.pk) == "not_yours"
        lifecycle.take(desk.omar, sent.pk)
        assert refused(lifecycle.release, nour, sent.pk) == "not_yours"
        lifecycle.transition(desk.omar, sent.pk, "waiting_for_requester")
        heard.clear()
        lifecycle.release(desk.omar, sent.pk)
        assert now(sent) == ("open", None)
        assert heard == [("released", desk.omar, {"previous": desk.omar})]
        lifecycle.take(nour, sent.pk)
        assert now(sent) == ("in_progress", nour)

    def test_assign(self, desk, sent, nour, heard):  # noqa: F811
        lifecycle.assign(desk.mona, sent.pk, desk.omar.id)
        assert now(sent) == ("in_progress", desk.omar)
        lifecycle.transition(desk.omar, sent.pk, "waiting_for_requester")
        lifecycle.assign(desk.mona, sent.pk, nour.id)
        lifecycle.assign(desk.mona, sent.pk, nour.id)
        assert now(sent) == ("waiting_for_requester", nour)
        lifecycle.assign(desk.mona, sent.pk, None)
        lifecycle.assign(desk.mona, sent.pk, None)
        assert now(sent) == ("open", None)
        assert [(name, data) for name, _, data in heard if name != "status_changed"] == [
            ("assigned", {"resolver": desk.omar, "previous": None}),
            ("assigned", {"resolver": nour, "previous": desk.omar}),
            ("released", {"previous": nour}),
        ]

    def test_assign_to_somebody_else(self, desk, sent, make_user, workspace):  # noqa: F811
        """Nobody but a resolver of this type, and the answer does not say why."""
        reader, elsewhere = make_user("reader@example.com"), make_user("elsewhere@example.com")
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="HR")
        give(elsewhere, "resolver", {"department": hr.id})
        give(reader, "reader", {"type": desk.laptop.id})
        for user in (reader, elsewhere, desk.sara, sent.issue.project):
            assert refused(lifecycle.assign, desk.mona, sent.pk, user.id) == "not_a_resolver"
        desk.omar.is_active = False
        desk.omar.save()
        assert refused(lifecycle.assign, desk.mona, sent.pk, desk.omar.id) == "not_a_resolver"
        assert now(sent) == ("open", None)

    def test_priority(self, desk, sent, heard):  # noqa: F811
        lifecycle.set_priority(desk.mona, sent.pk, "urgent")
        lifecycle.set_priority(desk.mona, sent.pk, "urgent")
        assert Issue.objects.get(id=sent.pk).priority == "urgent"
        assert heard == [("priority_changed", desk.mona, {"before": "none"})]

    def test_nobody_has_what_is_put_back_into_the_queue(self, desk, sent, nour, heard):  # noqa: F811
        """Otherwise it would be open and nobody could take it."""
        lifecycle.take(desk.omar, sent.pk)
        lifecycle.transition(desk.omar, sent.pk, "open")
        assert now(sent) == ("open", None)
        assert heard[-1] == ("status_changed", desk.omar, {"before": "in_progress", "previous": desk.omar})
        assert AuditEntry.objects.filter(action="request.assigned").count() == 1
        lifecycle.take(nour, sent.pk)

    @pytest.mark.feature("access")
    def test_who_is_taken_off_the_list(self, desk, sent, nour):  # noqa: F811
        """They can do nothing more with it at the next call, and the manager gives it to somebody else."""
        lifecycle.take(desk.omar, sent.pk)
        resolvers(desk, nour)
        assert now(sent) == ("open", None), "it went back to the queue with his role"
        for command, *args in (
            (lifecycle.release,),
            (lifecycle.transition, "resolved"),
            (lifecycle.resolve,),
            (lifecycle.take,),
        ):
            assert refused(command, desk.omar, sent.pk, *args) == "not_found"
        with changes.change(desk.mona, "test") as ch:
            set_people(ch, desk.laptop, viewers=[person(desk.omar)])
        assert refused(lifecycle.resolve, desk.omar, sent.pk) == "forbidden", "he may read it again"
        assert refused(lifecycle.release, desk.omar, sent.pk) == "not_yours"
        lifecycle.assign(desk.mona, sent.pk, nour.id)
        assert now(sent) == ("in_progress", nour)


@pytest.mark.feature("queue")
class TestTheAnswer:
    @pytest.fixture
    def resolved(self, desk, sent):  # noqa: F811
        lifecycle.take(desk.omar, sent.pk)
        return lifecycle.resolve(desk.omar, sent.pk)

    def test_confirm(self, desk, resolved, heard):  # noqa: F811
        assert resolved.resolved_at
        assert resolved.issue.completed_at, "as a finished task has"
        closed = lifecycle.confirm(desk.sara, resolved.pk)
        assert closed.closed_at >= closed.resolved_at
        assert now(closed) == ("closed", desk.omar)
        assert heard == [("closed", desk.sara, {})]

    def test_reopen(self, desk, resolved, nour, heard):  # noqa: F811
        reopened = lifecycle.reopen(desk.sara, resolved.pk)
        assert now(reopened) == ("in_progress", desk.omar)
        assert (reopened.resolved_at, reopened.issue.completed_at) == (None, None)
        assert heard == [("reopened", desk.sara, {"before": "resolved", "previous": desk.omar})]
        again = lifecycle.resolve(desk.omar, resolved.pk)
        assert again.resolved_at > resolved.resolved_at

    def test_reopen_when_the_resolver_has_left(self, desk, resolved, nour, heard):  # noqa: F811
        resolvers(desk, nour)
        reopened = lifecycle.reopen(desk.sara, resolved.pk)
        assert now(reopened) == ("open", None)
        assert reopened.resolved_at is None
        lifecycle.take(nour, resolved.pk)

    def test_who_works_on_it_takes_it_back(self, desk, resolved, heard):  # noqa: F811
        lifecycle.resolve(desk.omar, resolved.pk)
        assert heard == [], "it was resolved already"
        moved = lifecycle.transition(desk.omar, resolved.pk, "waiting_for_requester")
        assert (now(moved), moved.resolved_at) == (("waiting_for_requester", desk.omar), None)
        assert [name for name, *_ in heard] == ["status_changed"]


@pytest.mark.feature("queue")
class TestClosingByItself:
    @pytest.fixture
    def clock(self, monkeypatch):
        """`clock(days=3)` lets time pass, for the request and for the job. It starts at noon on a Sunday, the first
        working day of the organization."""
        today = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        start, passed = today + timedelta(days=(6 - today.weekday()) % 7 + 7), [timedelta(0)]
        monkeypatch.setattr(timezone, "now", lambda: start + passed[0])

        def wait(**time):
            passed[0] += timedelta(**time)
            jobs.run_due()

        return wait

    @pytest.fixture
    def resolved(self, desk, sent, clock):  # noqa: F811
        lifecycle.take(desk.omar, sent.pk)
        lifecycle.resolve(desk.omar, sent.pk)
        return sent

    def test_after_the_time(self, resolved, clock, heard):
        clock(days=6, hours=23)
        assert now(resolved)[0] == "resolved"
        clock(hours=1)
        assert now(resolved)[0] == "closed"
        assert heard == [("closed", None, {})]
        assert AuditEntry.objects.get(action="request.closed").actor_id is None
        assert set(Job.objects.filter(kind="req.close_resolved").values_list("state", "last_error")) == {("done", "")}

    def test_twice(self, resolved, clock, heard):
        payload = Job.objects.get(kind="req.close_resolved").payload
        clock(days=7)
        import_module("projectzero.req.jobs").close_resolved(payload)
        assert (now(resolved)[0], len(heard)) == ("closed", 1)

    @pytest.mark.parametrize("answer", ["reopen", "confirm"])
    def test_not_after_an_answer(self, desk, resolved, clock, heard, answer):  # noqa: F811
        clock(days=1)
        getattr(lifecycle, answer)(desk.sara, resolved.pk)
        expected = now(resolved)
        clock(days=8)
        assert (now(resolved), len(heard)) == (expected, 1)

    def test_the_time_starts_again(self, desk, resolved, clock):  # noqa: F811
        """There is one job for each request, and it has the time of the first. Friday and Saturday are not counted."""
        old = Job.objects.get(kind="req.close_resolved").payload
        clock(days=5)
        lifecycle.reopen(desk.sara, resolved.pk)
        lifecycle.resolve(desk.omar, resolved.pk)
        clock(days=2)
        import_module("projectzero.req.jobs").close_resolved(old)
        assert now(resolved)[0] == "resolved"
        clock(days=3, hours=23)
        assert now(resolved)[0] == "resolved"
        clock(hours=1)
        assert now(resolved)[0] == "closed"

    def test_holidays_of_its_department_are_not_counted(self, desk, sent, clock):  # noqa: F811
        tuesday = {"on": timezone.now().date() + timedelta(days=2), "name": {"en": "Holiday"}}
        with changes.change(desk.mona) as ch:
            departments.set_working_days(ch, desk.it, own=True, working_days=[6, 0, 1, 2, 3], holidays=[tuesday])
        lifecycle.take(desk.omar, sent.pk)
        lifecycle.resolve(desk.omar, sent.pk)
        clock(days=7, hours=23)
        assert now(sent)[0] == "resolved"
        clock(hours=1)
        assert now(sent)[0] == "closed"

    def test_a_request_that_is_gone(self, resolved, clock):
        Request.objects.system("test").filter(pk=resolved.pk).delete()
        clock(days=8)
        assert Job.objects.get(kind="req.close_resolved").state == "done"


@pytest.mark.feature("audit")
def test_what_is_recorded(desk, sent, nour, heard):  # noqa: F811
    """IDs and statuses. Handing back is a change of who has it, and there is no entry for a change that was none."""
    lifecycle.take(desk.omar, sent.pk)
    lifecycle.release(desk.omar, sent.pk)
    lifecycle.assign(desk.mona, sent.pk, nour.id)
    lifecycle.set_priority(desk.mona, sent.pk, "high")
    lifecycle.transition(nour, sent.pk, "waiting_for_requester")
    lifecycle.resolve(nour, sent.pk)
    lifecycle.reopen(desk.sara, sent.pk)
    lifecycle.resolve(nour, sent.pk)
    lifecycle.resolve(nour, sent.pk)
    lifecycle.confirm(desk.sara, sent.pk)

    omar, nours, sara, mona = (str(user.id) for user in (desk.omar, nour, desk.sara, desk.mona))
    entries = AuditEntry.objects.filter(target_type="request", target_id=sent.pk).order_by("id")[1:]
    assert [(str(entry.actor_id), entry.action, entry.before, entry.after) for entry in entries] == [
        (by, action, {"resolver": had, "status": before}, {"resolver": has, "status": after})
        for by, action, had, before, has, after in (
            (omar, "request.taken", None, "open", omar, "in_progress"),
            (omar, "request.assigned", omar, "in_progress", None, "open"),
            (mona, "request.assigned", None, "open", nours, "in_progress"),
            (nours, "request.resolved", nours, "waiting_for_requester", nours, "resolved"),
            (sara, "request.reopened", nours, "resolved", nours, "in_progress"),
            (nours, "request.resolved", nours, "in_progress", nours, "resolved"),
            (sara, "request.closed", nours, "resolved", nours, "closed"),
        )
    ]
    for entry in entries:
        assert (entry.private, entry.target_ref, entry.department_id) == (True, "IT-1", desk.it.id)

    history = IssueActivity.objects.filter(issue=sent.pk).order_by("created_at")
    assert list(history.values_list("field", "old_value", "new_value"))[1:6] == [
        ("assignees", None, omar),
        ("status", "open", "in_progress"),
        ("assignees", omar, None),
        ("status", "in_progress", "open"),
        ("assignees", None, nours),
    ]
    assert ("priority", "none", "high") in history.values_list("field", "old_value", "new_value")
    assert not Notification.objects.exclude(entity_name="pz").exists(), "nothing of Plane's tells anybody"
    assert IssueAssignee.objects.get(issue=sent.pk).project == desk.it.queue_project
    assert not desk.it.queue_project.project_projectmember.exists()


def test_what_fails_changes_nothing(desk, sent, heard):  # noqa: F811
    @events.on("taken")
    def fails(request, actor):
        raise RuntimeError

    with pytest.raises(RuntimeError):
        lifecycle.take(desk.omar, sent.pk)
    assert now(sent) == ("open", None)
    assert not AuditEntry.objects.filter(action="request.taken").exists()
