# SPDX-License-Identifier: AGPL-3.0-only

"""What nobody may learn from a notice, an email or the number on the bell."""

import pytest
from django.test import Client

from projectzero.core.job_models import Job
from projectzero.core.mail_models import Email
from projectzero.org import changes, projector
from projectzero.req import events, service
from projectzero.req.content import assignee
from projectzero.req.models import Assignment, Step
from projectzero.req.service import comments, decide, lifecycle
from projectzero.tests.desk import (  # noqa: F401
    as_if,
    ask_approval,
    asked,
    caller,
    desk,
    person,
    publish,
    send,
    set_people,
    staff,
    step,
    with_steps,
)
from projectzero.tests.give import ORG, give, lend
from projectzero.tests.unit.test_mail import relay, run_jobs_now  # noqa: F401
from projectzero.tests.unit.test_private_notes import MANAGES, RESOLVES, ask, put
from plane.db.models import Notification, User

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("notifications"),
    pytest.mark.feature("access"),
]

State = Assignment.State
BELL = "/api/workspaces/northwind/users/notifications/"
HAS_IT, EARLIER = "has the request", "in an earlier round"


@pytest.fixture
def lina(make_user):
    return make_user("lina@example.com", display_name="Lina")


@pytest.fixture
def taken(desk):  # noqa: F811
    """Sara's, and Omar has it."""
    return lifecycle.take(desk.omar, send(desk.sara, desk.laptop).pk)


def everything(user):
    """All that could tell the person something: the rows, the emails, Plane's inbox and the number on the bell."""
    projector.project([user.id])  # The inbox is for members of the workspace.
    client = Client()
    client.force_login(user)
    shown = [client.get(BELL + page) for page in ("", "?per_page=300&cursor=300:0:0", "unread/")]
    assert [answer.status_code for answer in shown] == [200, 200, 200]
    rows = Notification.all_objects.filter(receiver=user).order_by("created_at")
    emails = Job.objects.filter(kind="core.email", payload__to=user.email).order_by("created_at")
    return list(rows.values()), list(emails.values()), [answer.content for answer in shown]


def kinds(user):
    return [row.data["pz"]["kind"] for row in Notification.objects.filter(receiver=user).order_by("created_at")]


def say(author, request, private):
    comments.add(author, request.pk, "<p>The supplier is slow.</p>", private)


def leave(*users):
    User.objects.filter(id__in=[user.id for user in users]).update(is_active=False)


@pytest.mark.feature("queue")
class TestAPrivateNote:
    @pytest.mark.parametrize("roles", [(), (RESOLVES,), (MANAGES,), (RESOLVES, MANAGES), (RESOLVES, HAS_IT)])
    @pytest.mark.parametrize("side", ["requester", "submitted_by", *State.values, EARLIER])
    def test_is_not_told_to_the_other_side(self, desk, lina, taken, side, roles):  # noqa: F811
        """Neither to who asked or sent it for them, nor to anyone who is, was or will be asked to approve, whatever
        else they are."""
        put(desk, lina, *roles)
        if HAS_IT in roles:
            assignee.set(taken, lina, desk.mona)
        if side in State.values:
            ask(taken, lina, side)
        elif side == EARLIER:
            ask(taken, lina, State.DECIDED, cycle=1)
            as_if(taken, cycle=2)
        else:
            as_if(taken, **{side: lina})

        before, told = everything(lina), len(kinds(desk.mona))
        say(desk.omar, taken, private=True)
        assert everything(lina) == before
        assert len(kinds(desk.mona)) == told + 1, "the manager is told, so there was something to leak"

    def test_is_not_told_while_it_waits_for_approval(self, desk, staff):  # noqa: F811
        """With nothing but the commands. Huda decides now and Adam later, and both manage the department."""
        for name in ("Huda", "Adam"):
            give(staff[name], "manager", {"department": desk.it.id})
        request = ask_approval(desk, step("one", person(staff["Huda"])), step("two", person(staff["Adam"])))
        others = [desk.sara, desk.omar, *staff.values()]
        before = [everything(user) for user in others]
        say(desk.mona, request, private=True)
        assert [everything(user) for user in others] == before

    def test_is_told_to_those_who_read_it(self, desk, taken, lina):  # noqa: F811
        """Who has the request, and the managers. Lina could take it and does not have it."""
        put(desk, lina, RESOLVES)
        Notification.objects.all().delete()
        say(desk.mona, taken, private=True)
        [row] = Notification.objects.all()
        number = f"IT-{taken.issue.sequence_id}"
        assert (row.receiver, row.title) == (desk.omar, f"New private note on {number}")
        assert row.data["pz"]["kind"] == "request.comment"
        assert row.data["pz"]["text"].startswith(f"Mona added a private note to {number}.")
        say(desk.omar, taken, private=True)
        assert (kinds(desk.omar), kinds(desk.mona), kinds(lina)) == (["request.comment"], ["request.comment"], [])

    @pytest.mark.parametrize("when", ["it is sent again", "it is sent again, for a later step", "the next step begins"])
    def test_is_forgotten_when_its_reader_is_asked(self, desk, staff, when):  # noqa: F811
        """Huda manages the department and heard of the note. Then she has to approve, because others have left, and
        cannot read it any more. Its email waits for five minutes and would come after that."""
        huda, adam, lina = (staff[name] for name in ("Huda", "Adam", "Lina"))
        give(huda, "manager", {"department": desk.it.id})
        request = ask_approval(desk, step("one", person(lina)), step("two", person(adam)))
        say(desk.mona, request, private=True)
        assert "private note" in str(everything(huda)[0]) and "private note" in str(everything(huda)[1])

        if when == "the next step begins":
            leave(adam)
            decide.decide(lina, asked(lina, request).id, "approve")
        else:
            decide.decide(lina, asked(lina, request).id, "send_back", "The price is missing.")
            leave(adam if "later" in when else lina)
            decide.resubmit(desk.sara, request.pk)
        assert Assignment.objects.of(request).filter(approver=huda).exists()
        assert "private note" not in str(everything(huda))
        assert kinds(huda) == ([] if "later" in when else ["request.approval_needed"])


@pytest.mark.feature("access")
class TestEmergencyAccess:
    def test_brings_no_notices(self, desk, taken, lina):  # noqa: F811
        """It is for reading once, for a reason. Omar has the request and left the list of those who resolve them."""
        with changes.change(desk.mona, "test") as ch:
            set_people(ch, desk.laptop, resolvers=[person(lina)])
        lend(desk.omar, taken.pk)
        before = everything(desk.omar)
        for private in (False, True):
            say(desk.mona, taken, private)
        service.cancel(desk.sara, taken.pk)
        assert everything(desk.omar) == before

    def test_tells_nobody_of_what_is_not_open_yet(self, desk, staff):  # noqa: F811
        request = ask_approval(desk, step("one", person(staff["Huda"])))
        lend(desk.omar, request.pk)
        say(desk.sara, request, private=False)
        assert kinds(desk.omar) == []

    def test_takes_no_notice_from_who_has_another_way_in(self, desk, taken):  # noqa: F811
        lend(desk.omar, taken.pk)
        say(desk.sara, taken, private=False)
        assert kinds(desk.omar)[-1] == "request.comment"


def test_nothing_that_a_person_wrote_is_in_a_notice(desk, staff, relay):  # noqa: F811
    """Neither the title, an answer, a comment, a note nor a reason, in the row and in the email."""
    secret, huda = "CANARY", staff["Huda"]
    type = publish(desk.mona, desk.it, form=with_steps(step("one", person(huda))), resolvers=[person(desk.omar)])
    written = {"title": f"{secret} title", "text": f"{secret} answer", "long_text": f"{secret} long answer"}
    request, refused = (send(desk.sara, type, **written) for _ in range(2))

    decide.decide(huda, asked(huda, refused).id, "reject", f"{secret} reason")
    decide.decide(huda, asked(huda, request).id, "send_back", f"{secret} reason")
    run_jobs_now()
    decide.resubmit(desk.sara, request.pk)
    decide.decide(huda, asked(huda, request).id, "approve", f"{secret} approval")
    lifecycle.take(desk.omar, request.pk)
    for author, private in ((desk.sara, False), (desk.omar, False), (desk.omar, True)):
        comments.add(author, request.pk, f"<p>{secret} comment</p>", private)
    run_jobs_now()
    service.cancel(desk.sara, request.pk)
    run_jobs_now()

    told = {row.data["pz"]["kind"] for row in Notification.all_objects.all()}
    assert {"request.changes_requested", "request.rejected", "request.comment", "request.cancelled"} <= told
    assert secret not in str(list(Notification.all_objects.values()))
    assert secret not in str([list(model.objects.values()) for model in (Job, Email)])
    texts = [part.get_content() for *_, mail in relay.sent for part in mail.walk() if not part.is_multipart()]
    assert len(texts) > 10 and secret not in str([texts, [mail["Subject"] for *_, mail in relay.sent]])


@pytest.mark.feature("approvals")
class TestNobodyCanDecide:
    def test_an_org_admin_is_told_and_learns_nothing_of_the_request(self, desk, staff):  # noqa: F811
        """As when the role was given after the step was blocked. Before it, an org admin would have been asked."""
        request, adam = ask_approval(desk, step("one", person(staff["Huda"]))), staff["Adam"]
        give(adam, "admin", ORG)
        Notification.objects.all().delete()
        Job.objects.all().delete()
        events.emit("step_blocked", request, desk.sara, step=Step.objects.of(request).get())

        row, email = Notification.objects.get(), Job.objects.get()
        assert (row.receiver, row.entity_identifier, row.project, row.triggered_by) == (adam, desk.it.id, None, None)
        assert row.data["pz"] == {
            "kind": "request.no_approver",
            "title": "A request has no approver",
            "text": "A request of the type New laptop in IT has no approver who can decide.",
            "open": None,
        }
        stored = str([row.title, row.data, email.payload])
        for secret in (f"IT-{request.issue.sequence_id}", str(request.pk), "Sara", str(desk.sara.id), "colleague"):
            assert secret not in stored
        answers = [caller(adam)("GET", f"requests/{ref}/") for ref in (request.pk, "IT-9999")]
        assert [answer.status_code for answer in answers] == [404, 404]
        assert answers[0].content == answers[1].content

    def test_the_only_org_admin_asked_for_it(self, desk, staff):  # noqa: F811
        """Otherwise an org admin would decide. So they hear of it although they sent it themselves."""
        give(desk.sara, "admin", ORG)
        form = with_steps(step("one", person(staff["Huda"])))
        type = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])
        leave(desk.mona, staff["Huda"])
        assert send(desk.sara, type).blocked
        assert kinds(desk.sara) == ["request.no_approver"]
