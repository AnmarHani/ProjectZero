# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from projectzero.core.errors import not_found_response
from projectzero.org import changes
from projectzero.req import actions, detail, queues, rows, service, types
from projectzero.req.content import files
from projectzero.req.models import Request, Status
from projectzero.tests.desk import (  # noqa: F401
    ICON,
    answers,
    as_if,
    both,
    caller,
    desk,
    draft,
    field_ids,
    reader,
    person,
    publish,
    question,
    refusal,
    send,
    write,
)
from projectzero.tests.give import ORG, give
from plane.app.serializers.issue import IssueListDetailSerializer
from plane.db.models import Issue, IssueAssignee, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]

MINE = "me/requests/"
# Keys of Plane's rows that ours leave out, because a request never has them.
NOT_OURS = {
    "sort_order",
    "completed_at",
    "estimate_point",
    "parent_id",
    "updated_by",
    "is_draft",
    "archived_at",
    "cycle_id",
    "module_ids",
}


@pytest.fixture
def lina(make_user):
    return make_user("lina@example.com", display_name="Lina")


def ok(response):
    assert response.status_code == 200, response.content
    return response.json()


def read(user, request):
    return ok(caller(user)("GET", f"requests/{getattr(request, 'pk', request)}/"))


def listed(user, query=""):
    return ok(caller(user)("GET", f"{MINE}{query}"))["results"]


def in_status(desk, request, standard):  # noqa: F811
    return as_if(request, status=queues.status(desk.it.id, standard))


def is_unknown(response):
    return (response.status_code, response.content) == (404, not_found_response(RequestFactory().get("/")).content)


class TestRow:
    def test_is_one_of_plane_with_more(self, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        [row] = listed(desk.sara)
        print("\nmy requests:", json.dumps(ok(caller(desk.sara)("GET", MINE)), ensure_ascii=False))
        item = Issue.objects.get(id=request.pk)
        item.cycle_id = item.sub_issues_count = item.attachment_count = item.link_count = None
        planes = IssueListDetailSerializer(item).to_representation(item)
        assert set(row) == set(planes) - NOT_OURS | {"type_id", "pz"}

        pz = row.pop("pz")
        assert (row["id"], row["name"], row["sequence_id"]) == (str(request.pk), "For the new colleague", 1)
        assert (row["project_id"], row["state_id"]) == (str(item.project_id), str(item.state_id))
        assert (row["created_by"], row["type_id"]) == (str(desk.sara.id), str(item.type_id))
        assert (row["assignee_ids"], row["label_ids"], row["priority"]) == ([], [], "none")
        assert pz == {
            "number": "IT-1",
            "status": {"standard": "open", "label": "Open", "phrase": "Open"},
            "group": "under_way",
            "type": {"id": str(desk.laptop.id), "label": "New laptop", "icon": ICON},
            "department": {"id": str(desk.it.id), "code": "IT", "label": "IT"},
            "requester": {"id": str(desk.sara.id), "display_name": "Sara"},
            "team": None,
            "assignee": None,
            "assignees": [],
            "waiting_for": [],
            "step": None,
            "target": None,
            "cycle": 1,
        }

    def test_speaks_the_language_of_the_reader(self, desk):  # noqa: F811
        send(desk.sara, desk.laptop)
        desk.sara.profile.language = "ar"
        desk.sara.profile.save()
        [row] = listed(desk.sara)
        assert (row["pz"]["status"]["label"], row["pz"]["type"]["label"]) == ("مفتوح", "حاسوب جديد")
        assert row["pz"]["department"]["label"] == "تقنية المعلومات"

    @pytest.mark.feature("queue")
    @pytest.mark.parametrize(
        ("standard", "group"),
        {
            "draft": "draft",
            "waiting_for_approval": "under_way",
            "changes_requested": "needs_you",
            "open": "under_way",
            "in_progress": "under_way",
            "waiting_for_requester": "needs_you",
            "resolved": "needs_you",
            "closed": "closed",
            "rejected": "closed",
            "cancelled": "closed",
        }.items(),
    )
    def test_is_in_a_group(self, desk, standard, group):  # noqa: F811
        request = in_status(desk, send(desk.sara, desk.laptop), standard)
        assert [row["pz"]["group"] for row in listed(desk.sara)] == [group]
        for_others = "under_way" if group == "needs_you" else group
        assert read(desk.mona, request)["pz"]["group"] == for_others, "it waits for somebody else"

    def test_every_status_has_its_group(self):
        """The list above is complete."""
        [mark] = [m for m in TestRow.test_is_in_a_group.pytestmark if m.name == "parametrize"]
        assert {standard for standard, _ in mark.args[1]} == set(Status.Standard.values)

    @pytest.mark.feature("queue")
    def test_waits_for_the_one_who_works_on_it(self, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        IssueAssignee.objects.create(issue_id=request.pk, assignee=desk.omar, project=desk.it.queue_project)
        [row] = listed(desk.sara)
        assert (row["pz"]["waiting_for"], row["assignee_ids"]) == ([], [str(desk.omar.id)]), "he has not begun"
        in_status(desk, request, "in_progress")
        [row] = listed(desk.sara)
        assert row["pz"]["waiting_for"] == [{"id": str(desk.omar.id), "display_name": "Omar"}]


class TestMine:
    def test_is_what_the_person_asked_for(self, desk, lina):  # noqa: F811
        """The newest first. What they resolve, manage or may read is not in it."""
        first, second = send(desk.sara, desk.laptop, "First"), write(desk.sara, desk.laptop, "Second")
        own = send(desk.omar, desk.laptop, "Mine")
        assert [row["id"] for row in listed(desk.sara)] == [str(second.pk), str(first.pk)]
        assert [row["id"] for row in listed(desk.omar)] == [str(own.pk)]
        assert listed(desk.mona) == listed(lina) == []

    @pytest.mark.feature("portal")
    def test_holds_what_was_sent_for_somebody(self, desk, lina):  # noqa: F811
        request = as_if(send(desk.sara, desk.laptop), requester=lina)
        for user in (desk.sara, lina):
            [row] = listed(user)
            assert row["pz"]["requester"]["display_name"] == "Lina"
        assert read(lina, request)["pz"]["submitted_by"] == {"id": str(desk.sara.id), "display_name": "Sara"}

    def test_comes_in_pages(self, desk):  # noqa: F811
        sent = [str(write(desk.sara, desk.laptop).pk) for _ in range(5)][::-1]
        call, found, cursor, sizes = caller(desk.sara), [], "0", []
        while cursor:
            page = ok(call("GET", f"{MINE}?per_page=2&cursor={cursor}"))
            found += [row["id"] for row in page["results"]]
            sizes.append(len(page["results"]))
            cursor = page["next_cursor"]
        assert (found, sizes) == (sent, [2, 2, 1])
        assert ok(call("GET", f"{MINE}?per_page=5"))["next_cursor"] is None, "the last page is full"
        assert ok(call("GET", f"{MINE}?cursor=99")) == {"results": [], "next_cursor": None}
        for query in ("cursor=x", "cursor=-1", "per_page=0", "per_page=101", "cursor=" + "9" * 30):
            assert refusal(call("GET", f"{MINE}?{query}")) == (422, "invalid")

    def test_costs_the_same_for_any_number_of_rows(self, desk, django_assert_num_queries):  # noqa: F811
        def fill(count):
            for _ in range(count):
                request = in_status(desk, send(desk.sara, desk.laptop), "in_progress")
                for user in (desk.omar, desk.mona):
                    IssueAssignee.objects.create(issue_id=request.pk, assignee=user, project=desk.it.queue_project)

        call = caller(desk.sara)
        fill(1)
        call("GET", MINE)
        with CaptureQueriesContext(connection) as few:
            assert len(ok(call("GET", MINE))["results"]) == 1
        fill(4)
        with django_assert_num_queries(len(few)):
            assert len(ok(call("GET", MINE))["results"]) == 5


class TestDetail:
    def test_of_a_sent_request(self, desk):  # noqa: F811
        ids = field_ids(desk.laptop)
        screen = types.questions_of(types.definition(desk.laptop))[4]["options"][1]
        request = send(desk.sara, desk.laptop, number="1850", date="2027-01-31", dropdown=screen["id"])
        shown = read(desk.sara, request)
        print("\nrequest:", json.dumps(shown, ensure_ascii=False))
        [row] = listed(desk.sara)
        pz = shown.pop("pz")
        assert shown.pop("description_html") == ""
        assert {**shown, "pz": {key: pz.pop(key) for key in row["pz"]}} == row
        [section] = pz.pop("answers")
        assert section["section"] == "About the laptop"
        assert section["items"][0] == {
            "key": "key of text",
            "field_id": ids["text"],
            "type": "text",
            "label": "Model",
            "value": "T14",
            "display": "T14",
            "config": {},
            "files": [],
        }
        assert [(each["type"], each["value"], each["display"]) for each in section["items"]] == [
            ("text", "T14", "T14"),
            ("long_text", None, ""),
            ("number", "1850", "1850"),
            ("date", "2027-01-31", "2027-01-31"),
            ("dropdown", screen["id"], "15 inch"),
            ("checkbox", True, "Yes"),
        ]
        times = {name: pz.pop(name) for name in ("submitted_at", "opened_at")}
        assert all(times.values())
        assert [stop["kind"] for stop in pz.pop("route")] == ["submitted", "work", "done"]
        assert pz == {
            "form": None,
            "my_assignment": None,
            "readers": {
                "groups": [
                    {"kind": "you", "items": [reader(desk.sara)]},
                    {"kind": "resolvers", "items": [reader(desk.mona), reader(desk.omar)]},
                    {"kind": "managers", "items": [reader(desk.mona)]},
                ],
                "admins_can_read": False,
            },
            "actions": ["add_file", "cancel", "comment", "share"],
            "asked_before": None,
            "asked_again": [],
            "emergency": None,
            "deletion": None,
            "comment_count": 0,
            "files": [],
            "file_limits": files.limits(),
            "tasks": [],
            "resolved_at": None,
            "closed_at": None,
            "type_version": 1,
            "submitted_by": None,
            "looked_after_by": None,
            "assignable": [],
            "statuses": [],
            "rating": None,
        }

    def test_of_a_draft(self, desk):  # noqa: F811
        """With the form to go on writing, which is the one of the portal."""
        shown = read(desk.sara, write(desk.sara, desk.laptop, checkbox=False))
        print("\ndraft:", json.dumps(shown, ensure_ascii=False))
        portal = ok(caller(desk.sara)("GET", f"portal/types/{desk.laptop.id}/"))
        assert (shown["pz"]["form"], shown["pz"]["readers"]) == (portal["form"], portal["readers"])
        assert (shown["pz"]["actions"], shown["pz"]["submitted_at"]) == (["cancel", "edit", "submit"], None)
        assert shown["pz"]["answers"][0]["items"][5]["display"] == "No"

    def test_is_found_by_its_number_too(self, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        expected = read(desk.sara, request)
        for ref in ("IT-1", "it-1", "It-01", str(request.pk).upper(), request.pk.hex):
            assert read(desk.sara, ref) == expected, ref

    def test_in_arabic(self, desk):  # noqa: F811
        screen = types.questions_of(types.definition(desk.laptop))[4]["options"][0]
        request = send(desk.sara, desk.laptop, dropdown=screen["id"])
        desk.sara.profile.language = "ar"
        desk.sara.profile.save()
        [section] = read(desk.sara, request)["pz"]["answers"]
        assert section["section"] == "عن الحاسوب"
        assert [section["items"][index]["display"] for index in (4, 5)] == ["13 بوصة", "نعم"]

    @pytest.mark.feature("request_types")
    def test_shows_the_answers_in_the_form_they_were_given_in(self, desk):  # noqa: F811
        sent = send(desk.sara, desk.laptop, number="5")
        writing = write(desk.sara, desk.laptop, number="5")
        form = types.definition(desk.laptop)
        section = form["form"]["sections"][0]
        section["questions"] = [each for each in section["questions"] if each["type"] != "number"]
        section["questions"][0]["label"] = both("Which one?")
        with changes.change(desk.mona, "test") as ch:
            types.save_draft(ch, desk.laptop, form)
            types.publish(ch, desk.laptop)

        def questions(request):
            shown = read(desk.sara, request)["pz"]
            return shown["type_version"], [each["label"] for each in shown["answers"][0]["items"]]

        rest = ["Why do you need it?", "Needed by", "Screen", "My manager agrees"]
        assert questions(sent) == (1, ["Model", rest[0], "Price", *rest[1:]])
        assert questions(writing) == (2, ["Which one?", *rest])

    @pytest.mark.feature("portal")
    def test_says_who_reads_it(self, desk):  # noqa: F811
        """To others by the name of the requester. The org admins as it was when it was sent."""
        request, writing = send(desk.sara, desk.laptop), write(desk.sara, desk.laptop)
        with changes.change(desk.mona, "test") as ch:
            types.update(ch, desk.laptop, admins_can_read=True)
        readers = read(desk.omar, request)["pz"]["readers"]
        assert readers["groups"][0] == {"kind": "requester", "items": [reader(desk.sara)]}
        assert readers["admins_can_read"] is False
        assert read(desk.sara, writing)["pz"]["readers"]["admins_can_read"] is True
        shared = as_if(request, shared_with_admins_at=request.submitted_at)
        assert read(desk.sara, shared)["pz"]["readers"]["admins_can_read"] is True


@pytest.mark.feature("queue")
def test_what_each_person_may_do(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    found = {user.display_name: read(user, request)["pz"]["actions"] for user in (desk.sara, desk.omar, desk.mona)}
    assert found["Sara"] == ["add_file", "cancel", "comment", "share"]
    assert not {"cancel", "edit", "submit"} & {*found["Omar"], *found["Mona"]}
    assert "cancel" not in read(desk.sara, in_status(desk, request, "resolved"))["pz"]["actions"]
    assert read(desk.sara, service.cancel(desk.sara, write(desk.sara, desk.laptop).pk))["pz"]["actions"] == []


def test_others_add_to_it(desk, monkeypatch):  # noqa: F811
    """How later features put their keys into a row and a page, and their buttons on it."""
    for module, name in ((rows, "_more"), (detail, "_more"), (actions, "_providers")):
        monkeypatch.setattr(module, name, list(getattr(module, name)))
    one, two = send(desk.sara, desk.laptop), send(desk.sara, desk.laptop)
    rows.register_pz(lambda requests, user_id: {one.pk: {"step": len(requests)}})
    detail.register_pz(lambda requests, user_id: {one.pk: {"route": ["x"]}})
    actions.provider(lambda request, user_id, lines: {"x"} if "resolver" in lines else set())
    assert [row["pz"]["step"] for row in listed(desk.sara)] == [None, 2]
    shown = read(desk.omar, one)["pz"]
    assert (shown["step"], shown["route"], "x" in shown["actions"]) == (1, ["x"], True)
    assert read(desk.omar, two)["pz"]["route"] != ["x"]


@pytest.mark.feature("access")
class TestPrivacy:
    def test_what_is_closed_is_unknown(self, desk, lina, workspace):  # noqa: F811
        """A request of somebody else, a draft, no request at all, and a task of a project."""
        give(lina, "admin", ORG)
        sent, writing = send(desk.sara, desk.laptop), write(desk.sara, desk.laptop)
        with changes.automatic():
            closed = Project.objects.create(name="Closed", identifier="SHUT", network=0, workspace=workspace)
        task = Issue.objects.create(name="Task", project=closed)
        for user, refs in {
            lina: [sent.pk, "IT-1", writing.pk, "IT-2"],
            desk.omar: [writing.pk, "IT-2"],
            desk.mona: [writing.pk, "it-2"],
            desk.sara: [uuid.uuid4(), "IT-99", "HR-1", "SHUT-1", task.id, "IT-0", f"IT-{10**8}"],
        }.items():
            for ref in refs:
                assert is_unknown(caller(user)("GET", f"requests/{ref}/")), (user.email, ref)

    def test_what_is_no_reference_is_unknown(self, desk):  # noqa: F811
        send(desk.sara, desk.laptop)
        for ref in ("1", "IT", "IT-", "-1", "IT-1-1", "IT--1", "IT-x", "IT-%D9%A1", "x" * 300, "IT-1%0A", "%00", "I-1"):
            assert is_unknown(caller(desk.sara)("GET", f"requests/{ref}/")), ref

    def test_closed_and_unknown_cost_the_same(self, desk, lina, django_assert_num_queries):  # noqa: F811
        send(desk.sara, desk.laptop)
        call = caller(lina)
        call("GET", "requests/IT-1/")
        with CaptureQueriesContext(connection) as closed:
            call("GET", "requests/IT-1/")
        with django_assert_num_queries(len(closed)):
            call("GET", "requests/IT-99/")

    def test_a_number_that_is_somebody_elses_is_not_saved_to(self, desk, lina):  # noqa: F811
        request = write(desk.sara, desk.laptop)
        assert is_unknown(caller(lina)("PATCH", "requests/IT-1/", {"title": "x"}))
        assert ok(caller(desk.sara)("PATCH", "requests/it-1/", {"title": "x"}))["number"] == "IT-1"
        assert Request.objects.visible_to(desk.sara.id).get(pk=request.pk).issue.name == "x"
