# SPDX-License-Identifier: AGPL-3.0-only

"""Mentions, changed comments, the history of a request and who can read it."""

import pytest
from crum import impersonate
from django.utils import timezone

from projectzero.items.field_models import Field
from projectzero.org import changes, teams
from projectzero.req import detail, service
from projectzero.req.models import Request
from projectzero.req.service import comments, custom_fields, decide, lifecycle
from projectzero.tests.desk import (  # noqa: F401
    answers,
    as_if,
    ask_approval,
    asked,
    caller,
    desk,
    person,
    refusal,
    send,
    set_people,
    staff,
    step,
    write,
)
from projectzero.tests.give import EVERYONE, lend
from projectzero.tests.storage import storage, upload  # noqa: F401
from plane.db.models import IssueComment, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]


@pytest.fixture
def sent(desk):  # noqa: F811
    return send(desk.sara, desk.laptop)


def naming(*users, text="Look"):
    tags = "".join(
        f'<mention-component id="x" entity_identifier="{getattr(user, "id", user)}" entity_name="user_mention">'
        "</mention-component>"
        for user in users
    )
    return f"<p>{text} {tags}</p>"


def say(user, request, body, private=False):
    response = caller(user)("POST", f"requests/{request.pk}/comments/", {"body": body, "private": private})
    assert response.status_code == 201, response.content
    return response.json()


def offered(user, request, **query):
    address = f"requests/{request.pk}/mentions/?" + "&".join(f"{key}={value}" for key, value in query.items())
    response = caller(user)("GET", address)
    assert response.status_code == 200, response.content
    return [one["display_name"] for one in response.json()["results"]]


def told(user, request):
    """The titles of what the person has in the inbox about the request."""
    rows = Notification.objects.filter(receiver=user, entity_identifier=request.pk).order_by("created_at")
    return [row.title for row in rows]


def lines(user, request):
    response = caller(user)("GET", f"requests/{request.pk}/activity/")
    assert response.status_code == 200, response.content
    return response.json()["results"]


def kinds(user, request):
    return [line["kind"] for line in lines(user, request)]


class TestMentions:
    def test_offer_only_readers(self, desk, sent, staff):  # noqa: F811
        assert offered(desk.sara, sent) == ["Mona", "Omar"]
        assert offered(desk.mona, sent, q="SA") == ["Sara"]
        with changes.change(desk.mona, "test") as ch:
            set_people(ch, desk.laptop, viewers=[person(staff["Huda"])])
        assert offered(desk.sara, sent) == ["Huda", "Mona", "Omar"]

    def test_offer_fewer_in_a_private_note(self, desk, staff, sent):  # noqa: F811
        assert offered(desk.mona, sent, private="true") == ["Omar"], "never its requester"
        waiting = ask_approval(desk, step("Budget", person(staff["Huda"])), step("Buying", person(staff["Adam"])))
        assert offered(desk.sara, waiting) == ["Huda", "Mona"], "not Adam, who may not read it yet, nor the resolvers"
        assert offered(desk.mona, waiting, private="true") == []

    def test_refuse_like_the_comment(self, desk, sent, staff):  # noqa: F811
        address = f"requests/{sent.pk}/mentions/"
        assert refusal(caller(desk.sara)("GET", address + "?private=true")) == (403, "no_private_notes")
        assert refusal(caller(staff["Huda"])("GET", address)) == (404, "not_found")
        lend(staff["Huda"], sent.pk)
        assert refusal(caller(staff["Huda"])("GET", address)) == (403, "forbidden")
        assert "Huda" not in offered(desk.sara, sent), "that they read it once is no reason to write to them"

    def test_tell_who_is_named(self, desk, sent):  # noqa: F811
        made = say(desk.omar, sent, naming(desk.sara))
        assert str(desk.sara.id) in made["comment_html"]
        number = f"IT-{sent.issue.sequence_id}"
        assert told(desk.sara, sent)[-1:] == [f"You are mentioned in {number}"], "and not that there is a comment too"
        assert f"New comment on {number}" not in told(desk.sara, sent)

    def test_drop_everybody_else_and_do_not_say_so(self, desk, sent, staff):  # noqa: F811
        """A person who exists, one who does not, and the requester in a private note: all the same."""
        for user, body, private in (
            (desk.sara, naming(staff["Huda"]), False),
            (desk.sara, naming("7e9b4a53-93f5-4a9e-9e3c-000000000000"), False),
            (desk.omar, naming(desk.sara), True),
        ):
            made = say(user, sent, body, private)
            assert made["comment_html"] == "<p>Look </p>"
        assert told(staff["Huda"], sent) == []
        assert not any("mentioned" in title for title in told(desk.sara, sent))

    def test_of_somebody_who_reads_it_later(self, desk, staff):  # noqa: F811
        waiting = ask_approval(desk, step("Budget", person(staff["Huda"])), step("Buying", person(staff["Adam"])))
        assert say(desk.sara, waiting, naming(staff["Adam"]))["comment_html"] == "<p>Look </p>"
        assert told(staff["Adam"], waiting) == []

    def test_a_mention_alone_is_a_comment(self, desk, sent):  # noqa: F811
        assert "mention-component" in say(desk.sara, sent, naming(desk.omar, text=""))["comment_html"]


class TestChangeAComment:
    def change(self, user, request, id, body="<p>Better</p>", files=()):
        address = f"requests/{request.pk}/comments/{id}/"
        return caller(user)("PATCH", address, {"body": body, "files": list(files)})

    def test_by_its_writer(self, desk, sent, storage):  # noqa: F811
        made = say(desk.sara, sent, "<p>Wrose</p>")
        assert made["edited_at"] is None
        changed = self.change(desk.sara, sent, made["id"]).json()
        assert (changed["comment_html"], bool(changed["edited_at"])) == ("<p>Better</p>", True)
        assert refusal(self.change(desk.omar, sent, made["id"])) == (403, "forbidden")
        file = upload(caller(desk.sara), storage, sent, comment=True).json()
        assert self.change(desk.sara, sent, made["id"], files=[file["id"]]).json()["pz"]["files"] == [file]
        assert self.change(desk.sara, sent, made["id"], files=[file["id"]]).json()["pz"]["files"] == [file], "it stays"
        assert self.change(desk.sara, sent, made["id"]).json()["pz"]["files"] == []

    def test_for_15_minutes(self, desk, sent):  # noqa: F811
        made = say(desk.sara, sent, "<p>x</p>")
        IssueComment.objects.filter(id=made["id"]).update(created_at=timezone.now() - comments.CHANGEABLE)
        assert refusal(self.change(desk.sara, sent, made["id"])) == (409, "too_late")
        gone = caller(desk.sara)("DELETE", f"requests/{sent.pk}/comments/{made['id']}/")
        assert refusal(gone) == (409, "too_late")

    def test_a_private_note_is_not_there_for_others(self, desk, sent, staff):  # noqa: F811
        note = say(desk.omar, sent, "<p>x</p>", private=True)["id"]
        never = "7e9b4a53-93f5-4a9e-9e3c-000000000000"
        for user in (desk.sara, staff["Huda"]):
            assert self.change(user, sent, note).content == self.change(user, sent, never).content
            address = f"requests/{sent.pk}/comments/"
            answers = [caller(user)("DELETE", f"{address}{id}/") for id in (note, never)]
            assert [answer.status_code for answer in answers] == [404, 404]
        assert refusal(self.change(desk.mona, sent, note)) == (403, "forbidden")

    def test_tells_only_who_is_named_newly(self, desk, sent):  # noqa: F811
        made = say(desk.mona, sent, naming(desk.sara))
        before = len(told(desk.sara, sent))
        self.change(desk.mona, sent, made["id"], naming(desk.sara, desk.omar))
        assert len(told(desk.sara, sent)) == before
        assert "mentioned" in told(desk.omar, sent)[-1]


class TestActivity:
    def test_from_sending_to_closing(self, desk, staff):  # noqa: F811
        request = ask_approval(desk, step("Budget", person(staff["Huda"])))
        decide.decide(staff["Huda"], asked(staff["Huda"], request).id, "send_back", "Which model?")
        service.save_draft(desk.sara, request.pk, "Another title", answers(request.type, text="T16"))
        service.save_draft(desk.sara, request.pk, answers=answers(request.type, text="T17"))
        decide.resubmit(desk.sara, request.pk)
        decide.decide(staff["Huda"], asked(staff["Huda"], request).id, "approve")
        lifecycle.take(desk.omar, request.pk)
        lifecycle.set_priority(desk.mona, request.pk, "high")
        lifecycle.resolve(desk.omar, request.pk)
        lifecycle.reopen(desk.sara, request.pk)
        lifecycle.assign(desk.mona, request.pk, None)

        found = lines(desk.sara, request)
        assert [line["kind"] for line in found] == [
            *("sent", "step_started", "decided", "answers_changed", "sent_again", "step_started", "decided"),
            *("opened", "taken", "priority", "resolved", "reopened", "released"),
        ]
        by = {line["kind"]: line for line in found}
        assert by["sent"]["by"]["display_name"] == "Sara"
        assert found[2]["decision"] == "send_back" and found[2]["comment"] == "Which model?"
        assert by["decided"]["step"]["name"]["en"] == "Budget" and by["decided"]["for"] is None
        changed = {name and name["en"] for name in by["answers_changed"]["questions"]}
        assert changed == {None, "Model"}, "the title has no name of its own"
        assert by["priority"]["priority"] == "high"
        assert [by[kind]["who"]["display_name"] for kind in ("taken", "released")] == ["Omar", "Omar"]
        assert found == lines(desk.omar, request) == lines(staff["Huda"], request), "the same for every reader"

    def test_says_nothing_of_what_only_some_may_know(self, desk, sent, storage):  # noqa: F811
        before = [lines(user, sent) for user in (desk.sara, desk.omar)]
        say(desk.omar, sent, "<p>x</p>", private=True)
        lifecycle.take(desk.omar, sent.pk)
        after = lines(desk.sara, sent)
        assert [line["kind"] for line in after] == [*(line["kind"] for line in before[0]), "taken"]
        assert after == lines(desk.omar, sent)

    def test_leaves_out_the_fields_of_the_department(self, desk, sent):  # noqa: F811
        """Some may be limited to roles, and the line would name one."""
        field = Field.objects.create(scope_type="department", department=desk.it, name_en="Cost", type="text")
        lifecycle.take(desk.omar, sent.pk)
        custom_fields.write(desk.omar, sent.pk, str(field.id), "secret")
        assert kinds(desk.omar, sent) == ["sent", "taken"]

    def test_of_a_draft_and_for_others(self, desk, staff):  # noqa: F811
        writing = write(desk.sara, desk.laptop)
        assert lines(desk.sara, writing) == []
        for user in (desk.omar, staff["Huda"]):
            assert refusal(caller(user)("GET", f"requests/{writing.pk}/activity/")) == (404, "not_found")


class TestWhoCanReadThis:
    def groups(self, user, request):
        request = Request.objects.system("test").get(pk=request.pk)
        with impersonate(user):
            shown = detail.detail(request, user.id)["pz"]["readers"]
        return {group["kind"]: group["items"] for group in shown["groups"]}

    def test_names_the_reason_of_each(self, desk, staff):  # noqa: F811
        request = ask_approval(desk, step("Budget", person(staff["Huda"])), step("Buying", person(staff["Adam"])))
        lent = lend(staff["Lina"], request.pk)
        found = self.groups(desk.mona, request)
        assert [(one["label"], one["steps"], one["begun"]) for one in found["approvers"]] == [
            ("Adam", [2], False),
            ("Huda", [1], True),
        ]
        assert found["requester"][0]["id"] == desk.sara.id
        assert [(one["label"], one["until"]) for one in found["emergency"]] == [("Lina", lent.expires_at)]
        assert "sender" not in found

    def test_who_sent_it_for_somebody(self, desk, sent, staff):  # noqa: F811
        found = self.groups(desk.mona, as_if(sent, requester=staff["Lina"]))
        assert [found[kind][0]["label"] for kind in ("requester", "sender")] == ["Lina", "Sara"]
        assert "sender" not in self.groups(desk.sara, as_if(sent, requester=staff["Lina"]))

    def test_a_team_by_name_and_size_only(self, desk, sent, staff):  # noqa: F811
        with changes.change(desk.mona, "test") as ch:
            team = teams.create(ch, name_en="Finance")
            teams.add_member(ch, team, staff["Huda"])
            set_people(ch, desk.laptop, viewers=[{"kind": "team", "id": team.id}, EVERYONE])
        assert [one for one in self.groups(desk.sara, sent)["viewers"] if one["count"]] == [
            {"label": "Finance", "count": 1}
        ]

    def test_before_sending(self, desk):  # noqa: F811
        shown = caller(desk.sara)("GET", f"portal/types/{desk.laptop.id}/")
        assert shown.json()["readers"]["groups"][0]["items"][0]["id"] == str(desk.sara.id)
