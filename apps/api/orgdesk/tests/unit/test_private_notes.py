# SPDX-License-Identifier: AGPL-3.0-only

"""Who reads a private note, and what a comment does."""

from datetime import timedelta

import pytest
from crum import impersonate
from django.utils import timezone

from orgdesk.core.errors import Conflict, NotFound, OdError, Refused
from orgdesk.org import changes
from orgdesk.org.models import ItemAccess
from orgdesk.req import detail, events, queues, service, types, visibility
from orgdesk.req.content import assignee
from orgdesk.req.models import Assignment, Request, Step
from orgdesk.req.service import comments, lifecycle
from orgdesk.tests.desk import as_if, desk, person, send, write  # noqa: F401
from orgdesk.tests.give import ORG, give
from plane.db.models import IssueActivity, IssueComment, Notification

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-13.6")]

State = Assignment.State
RESOLVES, MANAGES = "resolves the type", "manages the department"
ASKED, SENT_IT = "asked for it", "sent it for somebody"


@pytest.fixture
def sent(desk):  # noqa: F811
    """With one comment of each kind."""
    request = send(desk.sara, desk.laptop)
    comments.add(desk.sara, request.pk, "<p>Is there any news?</p>", private=False)
    comments.add(desk.omar, request.pk, "<p>The supplier is slow.</p>", private=True)
    return request


@pytest.fixture
def lina(make_user):
    return make_user("lina@example.com", display_name="Lina")


def ask(request, user, state, cycle=1):
    """An approval step that asks this person, as far as it has come."""
    number = Step.objects.of(request).filter(cycle=cycle).count() + 1
    begun = None if state == State.UPCOMING else timezone.now()
    made = Step(request=request, cycle=cycle, number=number, name_en="Budget", rule="all", activated_at=begun)
    made.save(force_insert=True)
    Assignment(request=request, step=made, approver=user, state=state).save(force_insert=True)


def put(desk, user, *roles):  # noqa: F811
    if MANAGES in roles:
        give(user, "department_manager", {"department": desk.it.id})
    if RESOLVES in roles:
        give(user, "resolver", {"department": desk.it.id})
        with changes.change(desk.mona, "test") as ch:
            types.set_people(ch, desk.laptop, resolvers=[person(desk.omar), person(user)])


def page(user, request):
    with impersonate(user):
        return detail.detail(detail.find(user.id, str(request.pk)), user.id)["od"]


def reads(user, request):
    """The texts of the comments, after checking that the count and the buttons agree."""
    found = [comment.comment_stripped for comment in comments.list(user.id, request)]
    shown = page(user, request)
    assert shown["comment_count"] == len(found)
    may = comments.may_see_private(user.id, request, visibility.lines(user.id, request))
    assert ("private_note" in shown["actions"]) == may == ("The supplier is slow." in found)
    return found


PUBLIC, BOTH = ["Is there any news?"], ["Is there any news?", "The supplier is slow."]


@pytest.mark.parametrize(
    "is_, asked, expected",
    [
        ((RESOLVES,), None, BOTH),
        ((MANAGES,), None, BOTH),
        ((RESOLVES, MANAGES), None, BOTH),
        ((ASKED,), None, PUBLIC),
        ((SENT_IT,), None, PUBLIC),
        ((ASKED, RESOLVES), None, PUBLIC),
        ((ASKED, MANAGES), None, PUBLIC),
        ((SENT_IT, RESOLVES, MANAGES), None, PUBLIC),
        ((), State.WAITING, PUBLIC),
        ((), State.DECIDED, PUBLIC),
        ((), State.SUPERSEDED, PUBLIC),
        *(((role,), state, PUBLIC) for role in (RESOLVES, MANAGES) for state in State.values),
    ],
)
def test_who_reads_it(desk, sent, lina, is_, asked, expected):  # noqa: F811
    """Whoever does the work reads a note, unless they are on the other side of the request in any way."""
    put(desk, lina, *is_)
    if ASKED in is_:
        sent = as_if(sent, requester=lina)
    if SENT_IT in is_:
        sent = as_if(sent, submitted_by=lina)
    if asked:
        ask(sent, lina, asked)
    assert reads(lina, sent) == expected


def test_an_approver_of_an_earlier_round(desk, sent, lina):  # noqa: F811
    put(desk, lina, MANAGES)
    ask(sent, lina, State.CANCELLED, cycle=1)
    assert reads(lina, as_if(sent, cycle=2)) == PUBLIC


def test_an_approver_of_another_request(desk, sent, lina):  # noqa: F811
    put(desk, lina, MANAGES)
    ask(send(desk.sara, desk.laptop), lina, State.DECIDED)
    assert reads(lina, sent) == BOTH


class TestWhoOnlyReads:
    def test_a_listed_viewer(self, desk, sent, lina):  # noqa: F811
        with changes.change(desk.mona, "test") as ch:
            types.set_people(ch, desk.laptop, viewers=[person(lina)])
        assert reads(lina, sent) == PUBLIC

    @pytest.mark.parametrize("way", ["admins_can_read", "shared_with_admins_at"])
    def test_an_org_admin(self, sent, lina, way):
        give(lina, "org_admin", ORG)
        assert reads(lina, as_if(sent, **{way: timezone.now() if way.endswith("at") else True})) == PUBLIC

    def test_with_emergency_access(self, desk, sent, lina):  # noqa: F811
        """It is for reading. Whoever has another reason to open the request writes as before."""
        with changes.automatic():
            for user in (lina, desk.omar):
                ItemAccess.objects.create(
                    issue_id=sent.pk, user=user, reason="x", expires_at=timezone.now() + timedelta(hours=1)
                )
        assert reads(lina, sent) == PUBLIC
        assert refused(lina, sent, private=False) == refused(lina, sent, private=True) == "forbidden"
        assert "comment" not in page(lina, sent)["actions"]
        comments.add(desk.omar, sent.pk, "<p>Yes</p>", private=False)


def refused(user, request, private, body="<p>x</p>"):
    with pytest.raises(OdError) as error:
        comments.add(user, request.pk, body, private)
    assert isinstance(error.value, (Conflict, NotFound, Refused))
    return error.value.code


def test_who_writes(desk, sent, lina):  # noqa: F811
    before = IssueComment.objects.count()
    assert refused(desk.sara, sent, private=True) == "no_private_notes"
    assert refused(lina, sent, private=False) == refused(lina, sent, private=True) == "not_found"
    ask(sent, lina, State.WAITING)
    assert refused(lina, sent, private=True) == "no_private_notes"
    ask(sent, desk.omar, State.UPCOMING)
    assert refused(desk.omar, sent, private=True) == "no_private_notes"
    assert IssueComment.objects.count() == before
    for user in (desk.sara, lina, desk.omar, desk.mona):
        comments.add(user, sent.pk, "<p>Public</p>", private=False)
    assert comments.add(desk.mona, sent.pk, "<p>Private</p>", private=True).access == "INTERNAL"


def test_not_on_a_draft(desk):  # noqa: F811
    writing = write(desk.sara, desk.laptop)
    for stage in (writing, service.cancel(desk.sara, writing.pk)):
        assert refused(desk.sara, stage, private=False) == "not_sent"
    shown = page(desk.sara, writing)
    assert (shown["comment_count"], "comment" in shown["actions"]) == (0, False)


def test_is_plane_s_row(desk, sent):  # noqa: F811
    """In the queue, by its author, with what Plane's own copy of the text needs."""
    public, private = IssueComment.objects.filter(issue=sent.pk).order_by("created_at")
    assert [(each.access, each.actor) for each in (public, private)] == [
        ("EXTERNAL", desk.sara),
        ("INTERNAL", desk.omar),
    ]
    for comment in (public, private):
        assert (comment.project, comment.workspace) == (desk.it.queue_project, desk.it.queue_project.workspace)
        assert comment.description.description_html == comment.comment_html
    assert not Notification.objects.exists()


def test_others_hear_of_it(desk, sent, monkeypatch):  # noqa: F811
    heard = []
    monkeypatch.setattr(events, "_handlers", type(events._handlers)(list))
    events.on("commented")(lambda request, actor, **data: heard.append((request.pk, actor, data)))
    note = comments.add(desk.omar, sent.pk, "<p>x</p>", private=True)
    assert heard == [(sent.pk, desk.omar, {"comment_id": note.id, "private": True})]


class TestTheAnswerOfTheRequester:
    @pytest.fixture
    def waits(self, desk, sent):  # noqa: F811
        lifecycle.take(desk.omar, sent.pk)
        return lifecycle.transition(desk.omar, sent.pk, "waiting_for_requester")

    def status(self, request):
        return Request.objects.system("test").get(pk=request.pk).status.standard

    def test_brings_it_back_to_work(self, desk, waits):  # noqa: F811
        comments.add(desk.sara, waits.pk, "<p>It is in room 4.</p>", private=False)
        assert (self.status(waits), assignee.of(waits)) == ("in_progress", desk.omar)
        last = IssueActivity.objects.filter(issue=waits.pk).order_by("-created_at").first()
        assert (last.old_value, last.new_value) == ("waiting_for_requester", "in_progress")
        assert last.actor is None, "the system moved it"

    def test_also_of_who_sent_it_for_them(self, desk, waits, lina):  # noqa: F811
        as_if(waits, requester=lina)
        comments.add(desk.sara, waits.pk, "<p>It is in room 4.</p>", private=False)
        assert self.status(waits) == "in_progress"

    def test_nobody_else_moves_it(self, desk, waits):  # noqa: F811
        for user, private in ((desk.omar, False), (desk.omar, True), (desk.mona, False), (desk.mona, True)):
            comments.add(user, waits.pk, "<p>x</p>", private)
        assert self.status(waits) == "waiting_for_requester"

    @pytest.mark.parametrize("standard", ["waiting_for_approval", "open", "in_progress", "resolved", "closed"])
    def test_only_from_there(self, desk, sent, standard):  # noqa: F811
        as_if(sent, status=queues.status(desk.it.id, standard))
        comments.add(desk.sara, sent.pk, "<p>x</p>", private=False)
        assert self.status(sent) == standard


class TestText:
    def written(self, desk, sent, body):  # noqa: F811
        return comments.add(desk.sara, sent.pk, body, private=False).comment_html

    @pytest.mark.parametrize(
        "body, expected",
        [
            ("<p>Plain <strong>text</strong></p>", "<p>Plain <strong>text</strong></p>"),
            ("No HTML & none <needed", "No HTML &amp; none "),
            ("<p>a</p><script>alert(1)</script>", "<p>a</p>"),
            ('<p onclick="x()">a<img src="https://x.test/a.png" onerror="x()"></p>', "<p>a</p>"),
            ('<p>a<image-component src="5" width="35%"></image-component></p>', "<p>a</p>"),
            ('<p>Ask <mention-component id="1" entity_identifier="2">Omar</mention-component></p>', "<p>Ask Omar</p>"),
            ("<p>a<svg><img src=x></svg></p>", "<p>a</p>"),
        ],
    )
    def test_is_cleaned(self, desk, sent, body, expected):  # noqa: F811
        assert self.written(desk, sent, body) == expected

    @pytest.mark.parametrize("body", ["<p></p>", "<p> &nbsp; </p>", "<script>x</script>", '<img src="x">'])
    def test_has_to_say_something(self, desk, sent, body):  # noqa: F811
        with pytest.raises(OdError) as error:
            self.written(desk, sent, body)
        assert (error.value.status, error.value.code) == (422, "empty")

    def test_has_an_end(self, desk, sent):  # noqa: F811
        with pytest.raises(OdError) as error:
            self.written(desk, sent, "x" * (10 * 1024 * 1024 + 1))
        assert (error.value.status, error.value.code) == (422, "unreadable")
