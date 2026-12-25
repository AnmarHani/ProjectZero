# SPDX-License-Identifier: AGPL-3.0-only

"""Who hears what about a request, and when. What nobody may hear is in `contract/test_request_notices_privacy.py`."""

from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.core import jobs, notify
from projectzero.core.job_models import Job
from projectzero.org import changes
from projectzero.req import queues, service
from projectzero.req.content import assignee
from projectzero.req.service import comments, decide, lifecycle
from projectzero.tests.desk import (  # noqa: F401
    again,
    as_if,
    ask_approval,
    asked,
    caller,
    desk,
    person,
    publish,
    refusal,
    send,
    set_people,
    staff,
    step,
    with_steps,
    write,
)
from projectzero.tests.give import give
from projectzero.tests.unit.test_mail import relay, run_jobs_now  # noqa: F401
from plane.db.models import Notification

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("notifications")]

PREFERENCES = "me/notification-preferences/"


@pytest.fixture
def nour(desk, make_user):  # noqa: F811
    """Resolves laptops too, and manages nothing."""
    nour = make_user("nour@example.com", display_name="Nour")
    give(nour, "resolver", {"department": desk.it.id})
    resolvers(desk, desk.omar, nour)
    return nour


@pytest.fixture
def taken(desk):  # noqa: F811
    """Omar has it, and everything before is forgotten."""
    request = lifecycle.take(desk.omar, send(desk.sara, desk.laptop).pk)
    news()
    return request


def resolvers(desk, *users):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, resolvers=[person(user) for user in users])


def news():
    """What each person was told since the last time, by name. Afterwards nobody was told anything."""
    rows = Notification.objects.order_by("created_at").select_related("receiver")
    found = {(row.receiver.display_name, row.data["pz"]["kind"].removeprefix("request.")) for row in rows}
    assert len(found) == len(rows), "nobody is told twice"
    rows.delete()
    Job.objects.filter(kind="core.email").delete()
    return found


def left(user):
    """The kinds of notice that a person still has, and of the emails that wait."""
    rows = Notification.objects.filter(receiver=user).order_by("created_at")
    emails = Job.objects.filter(kind="core.email", state="queued", payload__to=user.email)
    return [row.data["pz"]["kind"] for row in rows], emails.count()


def press(user, request, decision="approve", comment="", number=1):
    return decide.decide(user, asked(user, request, number).id, decision, comment)


def test_from_sending_to_closing(desk, staff):  # noqa: F811
    steps = step("one", person(staff["Huda"])), step("two", person(staff["Lina"]))
    request = ask_approval(desk, *steps)
    for command, expected in (
        (None, {("Huda", "approval_needed")}),
        (lambda: press(staff["Huda"], request), {("Lina", "approval_needed")}),
        (
            lambda: press(staff["Lina"], request, number=2),
            {("Sara", "approved"), ("Omar", "in_queue"), ("Mona", "in_queue")},
        ),
        (lambda: lifecycle.take(desk.omar, request.pk), {("Sara", "progress")}),
        (
            lambda: lifecycle.transition(desk.omar, request.pk, "waiting_for_requester"),
            {("Sara", "answer_needed")},
        ),
        (lambda: lifecycle.resolve(desk.omar, request.pk), {("Sara", "confirm_needed")}),
        (lambda: lifecycle.reopen(desk.sara, request.pk), {("Omar", "progress")}),
        (lambda: lifecycle.resolve(desk.omar, request.pk), {("Sara", "confirm_needed")}),
        (lambda: lifecycle.confirm(desk.sara, request.pk), set()),
    ):
        if command:
            command()
        assert news() == expected


def test_who_sent_it_for_somebody_hears_the_same(desk, staff):  # noqa: F811
    """And neither of them hears of what they did themselves. Lina asks for it and Sara sends it."""
    request = as_if(ask_approval(desk, step("one", person(staff["Huda"]))), requester=staff["Lina"])
    news()
    press(staff["Huda"], request, "send_back", "The price is missing.")
    assert news() == {("Sara", "changes_requested"), ("Lina", "changes_requested")}
    decide.resubmit(desk.sara, request.pk)
    assert news() == {("Huda", "approval_needed")}
    press(staff["Huda"], request)
    news()
    lifecycle.take(desk.omar, request.pk)
    lifecycle.resolve(desk.omar, request.pk)
    news()
    lifecycle.confirm(staff["Lina"], request.pk)
    assert news() == {("Sara", "progress")}


class TestTheTable:
    def test_without_steps_it_is_in_the_queue_at_once(self, desk, nour):  # noqa: F811
        """Mona manages IT, and the Manager role resolves too."""
        send(desk.sara, desk.laptop)
        assert news() == {("Omar", "in_queue"), ("Nour", "in_queue"), ("Mona", "in_queue")}
        send(desk.omar, desk.laptop)
        assert news() == {("Nour", "in_queue"), ("Mona", "in_queue")}

    @pytest.mark.parametrize("decision, kind", [("reject", "rejected"), ("send_back", "changes_requested")])
    def test_the_end_of_an_approval(self, desk, staff, decision, kind):  # noqa: F811
        request = ask_approval(desk, step("one", person(staff["Huda"]), person(staff["Adam"])))
        assert news() == {("Huda", "approval_needed"), ("Adam", "approval_needed")}
        press(staff["Huda"], request, decision, "The price is missing.")
        assert news() == {("Sara", kind)}

    def test_whoever_approves_the_next_step_too_is_asked_again(self, desk, staff):  # noqa: F811
        request = ask_approval(desk, *(step(name, person(staff["Huda"])) for name in ("one", "two")))
        news()
        press(staff["Huda"], request)
        assert news() == {("Huda", "approval_needed")}

    def test_giving_it_to_somebody(self, desk, nour, taken):  # noqa: F811
        lifecycle.assign(desk.mona, taken.pk, nour.id)
        assert news() == {("Nour", "assigned")}
        lifecycle.release(nour, taken.pk)
        assert news() == set()
        give(nour, "manager", {"department": desk.it.id})
        lifecycle.assign(nour, taken.pk, nour.id)
        assert news() == set()

    @pytest.mark.parametrize("status", ["open", "in_progress"])
    def test_a_change_by_hand(self, desk, taken, status):  # noqa: F811
        as_if(taken, status=queues.status(desk.it.id, "waiting_for_requester"))
        lifecycle.transition(desk.mona, taken.pk, status)
        assert news() == {("Sara", "progress")}

    def test_reopened_after_its_resolver_left_the_list(self, desk, nour, taken):  # noqa: F811
        lifecycle.resolve(desk.omar, taken.pk)
        resolvers(desk, nour)
        news()
        lifecycle.reopen(desk.sara, taken.pk)
        assert (again(taken).status.standard, news()) == ("open", set())

    def test_it_closes_by_itself(self, desk, taken):  # noqa: F811
        lifecycle.resolve(desk.omar, taken.pk)
        news()
        resolved = timezone.now() - timedelta(days=14)
        as_if(taken, resolved_at=resolved)
        payload = {"request": str(taken.pk), "resolved_at": resolved.isoformat()}
        jobs.enqueue("req.close_resolved", payload)
        jobs.run_due()
        [row] = Notification.objects.all()
        assert (row.receiver, row.title) == (desk.sara, "IT-1: Closed")
        assert row.data["pz"]["text"] == "IT-1 closed by itself, because nobody answered after it was resolved."

    def test_cancelling(self, desk, taken):  # noqa: F811
        service.cancel(desk.sara, taken.pk)
        assert news() == {("Omar", "cancelled")}
        service.cancel(desk.sara, send(desk.sara, desk.laptop).pk)
        assert news() == {("Omar", "in_queue"), ("Mona", "in_queue")}, "nobody had it yet"

    def test_nobody_hears_of_a_draft(self, desk):  # noqa: F811
        service.cancel(desk.sara, write(desk.sara, desk.laptop).pk)
        # Only the change trigger's own reports, which reach no person.
        assert (news(), Job.objects.exclude(kind="items.changed").count()) == (set(), 0)


class TestAComment:
    def say(self, author, request, private=False):
        comments.add(author, request.pk, "<p>x</p>", private)
        return news()

    def test_goes_to_the_other_side(self, desk, nour, taken):  # noqa: F811
        assert self.say(desk.sara, taken) == {("Omar", "comment")}
        assert self.say(desk.omar, taken) == {("Sara", "comment")}
        assert self.say(desk.mona, taken) == {("Sara", "comment"), ("Omar", "comment")}

    def test_goes_to_all_resolvers_while_nobody_has_it(self, desk, nour):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        news()
        assert self.say(desk.sara, request) == {("Omar", "comment"), ("Nour", "comment"), ("Mona", "comment")}

    def test_is_heard_when_whoever_has_it_is_no_resolver_any_more(self, desk, nour, taken):  # noqa: F811
        resolvers(desk, nour)
        assert self.say(desk.sara, taken) == {("Nour", "comment"), ("Mona", "comment")}

    def test_that_is_the_answer_moves_the_request_silently(self, desk, taken):  # noqa: F811
        """The requester has just written it."""
        lifecycle.transition(desk.omar, taken.pk, "waiting_for_requester")
        news()
        assert self.say(desk.sara, taken) == {("Omar", "comment")}
        assert again(taken).status.standard == "in_progress"


class TestNoLongerTrue:
    def test_another_approver_decided(self, desk, staff):  # noqa: F811
        huda, adam = staff["Huda"], staff["Adam"]
        request = ask_approval(desk, step("one", person(huda), person(adam), rule="any"), step("two", person(adam)))
        other = ask_approval(desk, step("one", person(adam)))
        assert left(adam) == (["request.approval_needed"] * 2, 2)
        press(huda, request)
        assert left(adam) == (["request.approval_needed"] * 2, 2), "one for the other request, one for the next step"
        numbers = [row.data["pz"]["open"]["number"] for row in Notification.objects.filter(receiver=adam)]
        assert sorted(numbers) == sorted(queues.number(each.issue) for each in (request, other))

    @pytest.mark.parametrize("decision", ["approve", "reject", "send_back"])
    def test_one_decision_frees_the_others(self, desk, staff, decision):  # noqa: F811
        rule = "any" if decision == "approve" else "all"
        request = ask_approval(desk, step("one", person(staff["Huda"]), person(staff["Adam"]), rule=rule))
        press(staff["Huda"], request, decision, "x")
        assert left(staff["Adam"]) == ([], 0)

    @pytest.mark.parametrize("decision", ["approve", "reject", "send_back"])
    def test_the_own_one_is_read_after_deciding(self, desk, staff, decision):  # noqa: F811
        """Wherever the person decided. What asks them about another request is still new."""
        huda = staff["Huda"]
        request = ask_approval(desk, step("one", person(huda)), step("two", person(staff["Adam"])))
        ask_approval(desk, step("one", person(huda)))
        press(huda, request, decision, "x")
        told = Notification.objects.filter(receiver=huda).order_by("created_at")
        assert [row.read_at is None for row in told] == [False, True]

    def test_the_requester_cancels(self, desk, staff):  # noqa: F811
        steps = step("one", person(staff["Huda"])), step("two", person(staff["Lina"]), person(staff["Adam"]))
        request = ask_approval(desk, *steps)
        press(staff["Huda"], request)
        service.cancel(desk.sara, request.pk)
        assert {name: left(user) for name, user in staff.items()} == dict.fromkeys(staff, ([], 0))

    @pytest.mark.parametrize("how", ["given to another", "handed back", "opened by hand"])
    def test_somebody_else_resolves_it(self, desk, nour, how):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        lifecycle.assign(desk.mona, request.pk, desk.omar.id)
        assert left(desk.omar) == (["request.in_queue", "request.assigned"], 2)
        match how:
            case "given to another":
                lifecycle.assign(desk.mona, request.pk, nour.id)
            case "handed back":
                lifecycle.release(desk.omar, request.pk)
            case "opened by hand":
                lifecycle.transition(desk.mona, request.pk, "open")
        assert assignee.of(again(request)) == (nour if how == "given to another" else None)
        assert left(desk.omar) == ([], 0)


def unread(user):
    """The kinds of notice that the person has not read, when their inbox is read."""
    notify.settle(user.id)
    rows = Notification.objects.filter(receiver=user, read_at=None).order_by("created_at")
    return [row.data["pz"]["kind"].removeprefix("request.") for row in rows]


class TestUnreadUntilDone:
    """What asks for a decision or an answer stays unread until it is given, or nobody needs it any more."""

    def test_a_decision(self, desk, staff):  # noqa: F811
        huda = staff["Huda"]
        request = ask_approval(desk, step("one", person(huda)), step("two", person(staff["Adam"])))
        [asked] = Notification.objects.filter(receiver=huda)
        assert asked.data["pz"]["until_done"] is True
        assert unread(huda) == ["approval_needed"]
        press(huda, request)
        assert unread(huda) == [] and unread(staff["Adam"]) == ["approval_needed"]

    def test_an_answer(self, desk, taken):  # noqa: F811
        lifecycle.transition(desk.omar, taken.pk, "waiting_for_requester")
        assert unread(desk.sara) == ["answer_needed"]
        comments.add(desk.sara, taken.pk, "<p>Here it is.</p>", False)
        assert unread(desk.sara) == []

    @pytest.mark.parametrize("how", ["sent again", "withdrawn"])
    def test_changes(self, desk, staff, how):  # noqa: F811
        request = ask_approval(desk, step("one", person(staff["Huda"])))
        press(staff["Huda"], request, "send_back", "The price is missing.")
        assert unread(desk.sara) == ["changes_requested"]
        if how == "sent again":
            decide.resubmit(desk.sara, request.pk)
        else:
            service.cancel(desk.sara, request.pk)
        assert unread(desk.sara) == []

    @pytest.mark.parametrize("how", ["confirmed", "reopened", "closed by itself"])
    def test_a_confirmation(self, desk, taken, how):  # noqa: F811
        lifecycle.resolve(desk.omar, taken.pk)
        assert unread(desk.sara) == ["confirm_needed"]
        match how:
            case "confirmed":
                lifecycle.confirm(desk.sara, taken.pk)
            case "reopened":
                lifecycle.reopen(desk.sara, taken.pk)
            case "closed by itself":
                # Longer ago than the working days after which a resolved request closes.
                resolved = timezone.now() - timedelta(days=30)
                as_if(taken, resolved_at=resolved)
                jobs.enqueue("req.close_resolved", {"request": str(taken.pk), "resolved_at": resolved.isoformat()})
                jobs.run_due()
        assert "confirm_needed" not in unread(desk.sara)

    def test_news_is_read_when_opened(self, desk, taken):  # noqa: F811
        lifecycle.transition(desk.mona, taken.pk, "open")
        [row] = Notification.objects.filter(receiver=desk.sara)
        assert "until_done" not in row.data["pz"] and unread(desk.sara) == ["progress"]


class TestSwitches:
    def switch_off(self, user, kind):
        body = {"results": [{"kind": kind, "in_app": False, "email": False}]}
        return caller(user)("PUT", PREFERENCES, body)

    @pytest.mark.feature("notifications")
    def test_what_needs_no_action(self, desk, taken):  # noqa: F811
        assert self.switch_off(desk.sara, "request.progress").status_code == 200
        lifecycle.transition(desk.mona, taken.pk, "open")
        assert left(desk.sara) == ([], 0)

    @pytest.mark.feature("notifications")
    def test_what_waits_for_the_person(self, desk):  # noqa: F811
        assert refusal(self.switch_off(desk.sara, "request.approval_needed")) == (422, "notice_needs_action")

    def test_all_kinds_are_listed(self, desk):  # noqa: F811
        listed = caller(desk.sara)("GET", PREFERENCES).json()["results"]
        assert {row["kind"]: row["needs_action"] for row in listed if row["group"]["key"] in ("requests", "teams")} == {
            "request.approval_needed": True,
            "request.changes_requested": True,
            "request.rejected": False,
            "request.approved": False,
            "request.in_queue": False,
            "request.assigned": True,
            "request.progress": False,
            "request.answer_needed": True,
            "request.confirm_needed": True,
            "request.comment": False,
            "request.mentioned": False,
            "request.cancelled": False,
            "request.sent_for_you": False,
            "request.shared": False,
            "request.target_near": False,
            "request.target_missed": False,
            "request.deletion_asked": True,
            "request.deletion": False,
            "request.no_approver": True,
            "team.join_waiting": True,
            "team.join_invited": False,
            "team.join_declined": False,
            "team_work.arrived": False,
        }


class TestEmail:
    def texts(self, relay):  # noqa: F811
        """{the recipient: the subject and the text of each email to them}"""
        found = {}
        for _, [to], message in relay.sent:
            text = " ".join(message.get_body(("plain",)).get_content().split())
            found.setdefault(to, []).append((message["Subject"].strip(), text))
        return found

    def test_waits_only_if_nothing_is_needed(self, desk, staff, relay):  # noqa: F811
        """The second and third step of the work are one email."""
        request = ask_approval(desk, step("one", person(staff["Huda"])))
        jobs.run_due()
        assert list(self.texts(relay)) == ["huda@example.com"]
        press(staff["Huda"], request)
        lifecycle.take(desk.omar, request.pk)
        lifecycle.transition(desk.mona, request.pk, "open")
        jobs.run_due()
        assert len(relay.sent) == 1
        [waits] = Job.objects.filter(state="queued", payload__to="sara@example.com")
        assert timedelta(minutes=4) < waits.run_at - timezone.now() <= timedelta(minutes=5)

        run_jobs_now()
        [(subject, text)] = self.texts(relay)["sara@example.com"]
        number = queues.number(request.issue)
        assert subject == f"{number}: Open"
        for sentence in (
            f"Huda gave the last approval for {number}. It now waits for someone in IT to take it.",
            f"Omar took {number} and is working on it.",
            f"Mona changed the status of {number} to Open.",
        ):
            assert sentence in text

    @pytest.mark.feature("access")
    def test_is_dropped_when_access_ends_before_it_is_sent(self, desk, nour, relay):  # noqa: F811
        send(desk.sara, desk.laptop)
        resolvers(desk, nour)
        run_jobs_now()
        assert set(self.texts(relay)) == {"nour@example.com", "mona@example.com"}, "not to Omar any more"

    @pytest.mark.feature("notifications")
    @pytest.mark.feature("queue")
    def test_is_in_the_language_of_its_reader(self, desk, staff, relay):  # noqa: F811
        """And opens the request."""
        profile = staff["Adam"].profile
        profile.language = "ar"
        profile.save()
        steps = step("IT budget", person(staff["Huda"]), person(staff["Adam"])), step("two", person(staff["Lina"]))
        steps[0]["name"]["ar"] = "ميزانية تقنية المعلومات"
        request = ask_approval(desk, *steps)
        jobs.run_due()
        number, sent = queues.number(request.issue), self.texts(relay)
        [(subject, text)] = sent["huda@example.com"]
        assert subject == f"{number}: Waiting for approval (step 1 of 2: IT budget)"
        assert f"Sara sent {number} and it needs your approval. The request type is New laptop." in text
        assert "Open the request" in text and f"http://localhost:3000/northwind/browse/{number}/" in text
        [(subject, text)] = sent["adam@example.com"]
        assert subject == f"{number}: بانتظار الموافقة (الخطوة 1 من 2: ميزانية تقنية المعلومات)"
        assert f"الطلب {number} من Sara بانتظار موافقتك. نوع الطلب: حاسوب جديد." in text
        assert "فتح الطلب" in text

        [row] = Notification.objects.filter(receiver=staff["Huda"])
        assert row.data["pz"]["open"] == {"type": "request", "id": str(request.pk), "number": number}


def test_every_text_is_filled_in(desk, staff):  # noqa: F811
    """With all that its sentence names, in one walk through the events that the tests above do not read."""
    form = with_steps(step("one", person(staff["Huda"])))
    type = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])
    request, refused = send(desk.sara, type), send(desk.sara, type)
    press(staff["Huda"], refused, "reject", "x")
    press(staff["Huda"], request, "send_back", "x")
    decide.resubmit(desk.sara, request.pk)
    press(staff["Huda"], request)
    lifecycle.assign(desk.mona, request.pk, desk.omar.id)
    comments.add(desk.mona, request.pk, "<p>x</p>", private=False)
    lifecycle.transition(desk.omar, request.pk, "waiting_for_requester")
    lifecycle.resolve(desk.omar, request.pk)
    lifecycle.reopen(desk.sara, request.pk)
    service.cancel(desk.sara, request.pk)

    number, no = queues.number(request.issue), queues.number(refused.issue)
    told = [(row.title, row.data["pz"]["text"]) for row in Notification.objects.order_by("created_at")]
    assert told == [
        (
            f"{no}: Waiting for approval (step 1 of 1: one)",
            f"Sara sent {no} and it needs your approval. The request type is New laptop.",
        ),
        (f"{no} was rejected", f"Huda rejected {no} at the step one. The reason is in the request."),
        (
            f"{number} was sent back to you",
            f"Huda sent {number} back to you: see the comment. Change what is needed and send it again.",
        ),
        (
            f"{number} is approved",
            f"Huda gave the last approval for {number}. It now waits for someone in IT to take it.",
        ),
        *[
            (
                f"{number} is open and can be taken",
                f"Sara sent {number} and it is ready for someone to take it. The request type is New laptop.",
            )
        ]
        * 2,  # Omar, and Mona, who manages IT
        (f"{number} is yours now", f"Mona assigned {number} to you. The request type is New laptop."),
        *[(f"New comment on {number}", f"Mona commented on {number}.")] * 2,
        (
            f"{number} needs your answer",
            f"Omar needs your answer before work on {number} goes on: see the comments.",
        ),
        (
            f"{number} is resolved: check the result",
            f"Omar resolved {number}. Confirm that it is done, or reopen it. Without an answer it closes by itself.",
        ),
        (f"{number}: In progress", f"Sara reopened {number}. Its status is now In progress."),
        (f"{number} was cancelled", f"Sara cancelled {number}. Nothing more is needed from you."),
    ]
