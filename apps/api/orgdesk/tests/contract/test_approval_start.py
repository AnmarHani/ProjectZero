# SPDX-License-Identifier: AGPL-3.0-only

"""A request that has to be approved, from sending it to the moment before the first decision."""

import json

import pytest
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from orgdesk.core.errors import not_found_response
from orgdesk.org import changes, groups
from orgdesk.org.models import Person
from orgdesk.req import events, service, types, visibility
from orgdesk.req.models import Assignment, Request, Step
from orgdesk.tests.desk import (  # noqa: F401
    DEPARTMENT_MANAGER,
    REQUESTERS_MANAGER,
    as_if,
    both,
    caller,
    desk,
    person,
    publish,
    refusal,
    send,
    step,
    with_steps,
    write,
)
from orgdesk.tests.give import ORG, give, take
from plane.db.models import User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-12.4")]


@pytest.fixture
def staff(desk, make_user):  # noqa: F811
    """Lina manages Sara. Huda and Adam are asked for their approval."""
    found = {name: make_user(f"{name.lower()}@example.com", display_name=name) for name in ("Lina", "Huda", "Adam")}
    with changes.automatic():
        Person.objects.filter(user=desk.sara).update(manager=found["Lina"])
    return found


@pytest.fixture
def laptop(desk, staff):  # noqa: F811
    """First the manager of who asks, then Huda and Adam together."""
    budget = step("budget", person(staff["Huda"]), person(staff["Adam"]))
    budget["name"] = both("IT budget", "ميزانية التقنية")
    form = with_steps(step("manager", REQUESTERS_MANAGER, rule="any"), budget)
    return publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])


def read(user, request):
    response = caller(user)("GET", f"requests/{request.pk}/")
    assert response.status_code == 200, response.content
    return response.json()


def is_unknown(user, request):
    response = caller(user)("GET", f"requests/{request.pk}/")
    return (response.status_code, response.content) == (404, not_found_response(RequestFactory().get("/")).content)


def named(user):
    return {"id": str(user.id), "display_name": user.display_name}


def test_sending_asks_the_first_and_names_them_all(desk, staff, laptop):  # noqa: F811
    request = write(desk.sara, laptop)
    sent = caller(desk.sara)("POST", f"requests/{request.pk}/submit/").json()
    print("\nsend with steps:", json.dumps(sent, ensure_ascii=False))
    assert sent["status"] == {"standard": "waiting_for_approval", "label": "Waiting for approval"}
    assert sent["next"] == {"kind": "approval", "step": 1, "waiting_for": [named(staff["Lina"])]}
    first, second = sent["steps"]
    assert first.pop("since")
    same = {"skip_reason": None, "flagged": False, "decisions": []}
    assert first == {
        "number": 1,
        "name": {"en": "manager", "ar": "", "label": "manager"},
        "rule": "any",
        "state": "current",
        "approvers": [{**named(staff["Lina"]), "state": "waiting"}],
        "progress": {"approved": 0, "of": 1},
        **same,
    }
    assert second == {
        "number": 2,
        "name": {"en": "IT budget", "ar": "ميزانية التقنية", "label": "IT budget"},
        "rule": "all",
        "state": "not_started",
        "since": None,
        "approvers": [{**named(staff[name]), "state": "upcoming"} for name in ("Adam", "Huda")],
        "progress": {"approved": 0, "of": 2},
        **same,
    }

    request = Request.objects.visible_to(desk.sara.id).get()
    assert (request.opened_at, request.blocked, request.cycle) == (None, False, 1)
    assert request.issue.state == request.status.state
    sources = Assignment.objects.of(request).filter(approver=staff["Lina"]).values_list("sources", flat=True)
    assert list(sources) == [[REQUESTERS_MANAGER]]


@pytest.mark.fr("FR-13.2")
def test_the_status_names_the_step_and_who_has_it(desk, staff, laptop):  # noqa: F811
    request = send(desk.sara, laptop)
    [row] = caller(desk.sara)("GET", "me/requests/").json()["results"]
    print("\nrow:", json.dumps(row["od"], ensure_ascii=False))
    assert row["od"]["status"]["phrase"] == "Waiting for approval (step 1 of 2: manager)"
    assert row["od"]["step"] == {"number": 1, "of": 2, "name": "manager"}
    assert (row["od"]["waiting_for"], row["od"]["group"]) == ([named(staff["Lina"])], "under_way")

    desk.sara.profile.language = "ar"
    desk.sara.profile.save()
    od = read(desk.sara, request)["od"]
    assert od["status"]["phrase"] == "بانتظار الموافقة (الخطوة 1 من 2: manager)"
    assert od["route"][2]["name"]["label"] == "ميزانية التقنية"


def test_the_route_on_its_page(desk, staff, laptop):  # noqa: F811
    request = send(desk.sara, laptop)
    shown = read(desk.sara, request)["od"]
    print("\nroute:", json.dumps(shown["route"], ensure_ascii=False))
    submitted, *steps, work, done = shown["route"]
    assert submitted.pop("at") == shown["submitted_at"]
    assert submitted == {"kind": "submitted", "state": "finished", "by": named(desk.sara)}
    assert [(stop["kind"], stop["number"], stop["state"]) for stop in steps] == [
        ("step", 1, "current"),
        ("step", 2, "not_started"),
    ]
    assert (work, done) == ({"kind": "work", "state": "not_started"}, {"kind": "done", "state": "not_started"})
    assert read(desk.sara, write(desk.sara, laptop))["od"]["route"] == [], "nobody is worked out for a draft"


def test_the_route_without_steps(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)

    def states():
        return [stop["state"] for stop in read(desk.sara, request)["od"]["route"]]

    assert states() == ["finished", "current", "not_started"]
    for standard, expected in {
        "in_progress": ["finished", "current", "not_started"],
        "resolved": ["finished", "finished", "current"],
        "closed": ["finished", "finished", "finished"],
        "cancelled": ["finished", "not_started", "not_started"],
    }.items():
        as_if(request, status=service.base.queues.status(desk.it.id, standard))
        assert states() == expected, standard


@pytest.mark.fr("FR-11.7")
def test_what_is_said_before_sending(desk, staff, laptop, make_user):  # noqa: F811
    """The steps as they were written. Once it is sent, the people who were worked out."""
    with changes.change(desk.it.queue_project.created_by, "test") as ch:
        team = groups.create(ch, name_en="Finance approvers")
        for user in (staff["Huda"], make_user("gone@example.com")):
            groups.add_member(ch, team, user)
    User.objects.filter(email="gone@example.com").update(is_active=False)
    lines = [REQUESTERS_MANAGER, DEPARTMENT_MANAGER, person(staff["Huda"]), {"kind": "group", "id": str(team.id)}]
    type = publish(
        desk.mona,
        desk.it,
        form=with_steps(step("one", *lines, rule="any"), step("two", person(staff["Huda"]))),
        resolvers=[person(desk.omar)],
    )
    listed = caller(desk.sara)("GET", "portal/types/").json()["results"][0]["types"]
    assert {row["id"]: row["steps"] for row in listed} == {str(type.id): 2, str(laptop.id): 2, str(desk.laptop.id): 0}

    shown = caller(desk.sara)("GET", f"portal/types/{type.id}/").json()
    print("\nportal:", json.dumps({key: shown[key] for key in ("steps", "readers")}, ensure_ascii=False))
    huda = {"label": "Huda", "count": None}
    written = [{"label": "Your manager", "count": None}, {"label": "Managers of IT", "count": None}, huda]
    written.append({"label": "Finance approvers", "count": 1})
    assert shown["steps"] == [
        {
            "number": 1,
            "name": {"en": "one", "ar": "", "label": "one"},
            "rule": "any",
            "approvers": written,
        },
        {"number": 2, "name": {"en": "two", "ar": "", "label": "two"}, "rule": "all", "approvers": [huda]},
    ]
    kinds = {group["kind"]: group["items"] for group in shown["readers"]["groups"]}
    assert list(kinds) == ["you", "approvers", "resolvers", "managers"]
    assert kinds["approvers"] == written, "each once"
    assert read(desk.sara, write(desk.sara, type))["od"]["readers"] == shown["readers"]

    request = send(desk.sara, type)
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, type, with_steps(step("one", person(staff["Adam"]))))
        types.publish(ch, type)
    kinds = {group["kind"]: group["items"] for group in read(desk.sara, request)["od"]["readers"]["groups"]}
    assert [item["label"] for item in kinds["approvers"]] == ["Huda", "Lina", "Mona"], "those of this request"


@pytest.mark.fr("FR-12.10")
def test_whoever_sends_it_is_not_asked(desk, staff, laptop):  # noqa: F811
    """Huda asks. At her own step only Adam is left, besides her manager, whom she does not have."""
    request = send(staff["Huda"], laptop)
    route = read(staff["Huda"], request)["od"]["route"]
    assert [stop["flagged"] for stop in route[1:3]] == [True, False], "she has no manager, so Mona is asked"
    assert [[one["display_name"] for one in stop["approvers"]] for stop in route[1:3]] == [["Mona"], ["Adam"]]
    assert not Assignment.objects.asked(staff["Huda"].id).exists()


@pytest.mark.fr("FR-12.11")
class TestNobodyLeft:
    @pytest.fixture
    def only_huda(self, desk, staff):  # noqa: F811
        """A type that only Huda approves, and she has left."""
        form = with_steps(step("budget", person(staff["Huda"])), step("second", person(staff["Huda"])))
        type = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])
        User.objects.filter(id=staff["Huda"].id).update(is_active=False)
        return type

    def test_an_org_admin_is_asked_and_opens_this_request_only(self, desk, staff, only_huda):  # noqa: F811
        give(staff["Adam"], "org_admin", ORG)
        User.objects.filter(id=desk.mona.id).update(is_active=False)
        other, request = send(desk.sara, desk.laptop), send(desk.sara, only_huda)
        first = Step.objects.of(request).get(number=1)
        assert (first.flagged_fallback, first.rule) == (True, "any")
        assert visibility.lines(staff["Adam"].id, request) == {"approver"}
        assert read(staff["Adam"], request)["od"]["route"][1]["flagged"] is True
        assert is_unknown(staff["Adam"], other)
        assert Request.objects.visible_to(staff["Adam"].id).count() == 1

    def test_it_waits_when_there_is_nobody_at_all(self, desk, staff, only_huda, monkeypatch):  # noqa: F811
        monkeypatch.setattr(events, "_handlers", type(events._handlers)(list))
        heard = []
        for name in ("step_started", "step_blocked", "opened"):
            events.on(name)(
                lambda request, actor, name=name, **data: heard.append((name, data["step"].number, request.blocked))
            )
        User.objects.filter(id=desk.mona.id).update(is_active=False)
        request = send(desk.sara, only_huda)
        assert heard == [("step_blocked", 1, True)]
        assert (request.status.standard, request.blocked, request.opened_at) == ("waiting_for_approval", True, None)
        od = read(desk.sara, request)["od"]
        assert od["status"]["phrase"] == (
            "Waiting for approval (step 1 of 2: budget). Nobody can decide at this step yet."
        )
        assert (od["waiting_for"], od["route"][1]["approvers"]) == ([], [])


def test_the_first_step_is_announced(desk, staff, laptop, monkeypatch):  # noqa: F811
    """When everything is written: who is asked may open it by then."""
    monkeypatch.setattr(events, "_handlers", type(events._handlers)(list))
    heard = []

    @events.on("step_started")
    def listen(request, actor, step):
        seen = Request.objects.visible_to(staff["Lina"].id).filter(pk=request.pk).exists()
        heard.append((request.status.standard, actor, step.number, seen))

    send(desk.sara, laptop)
    assert heard == [("waiting_for_approval", desk.sara, 1, True)]


class TestWhoOpensIt:
    @pytest.mark.fr("FR-13.3")
    def test_not_the_resolver_while_it_waits(self, desk, staff, laptop):  # noqa: F811
        request = send(desk.sara, laptop)
        assert is_unknown(desk.omar, request)
        assert visibility.lines(desk.mona.id, request) == {"manager"}

    @pytest.mark.fr("FR-14.1")
    def test_an_approver_from_when_it_is_their_turn(self, desk, staff, laptop):  # noqa: F811
        request = send(desk.sara, laptop)
        assert visibility.lines(staff["Lina"].id, request) == {"approver"}
        assert read(staff["Lina"], request)["od"]["actions"] == []
        for name in ("Huda", "Adam"):
            assert is_unknown(staff[name], request)
            assert not Assignment.objects.asked(staff[name].id).exists()
        [waiting] = Assignment.objects.asked(staff["Lina"].id)
        for state, opens in {
            "waiting": True,
            "decided": True,
            "superseded": True,
            "removed": False,
            "cancelled": False,
            "upcoming": False,
        }.items():
            Assignment.objects.of(request).filter(pk=waiting.pk).update(state=state)
            assert visibility.lines(staff["Lina"].id, request) == ({"approver"} if opens else set()), state


def test_many_waiting_requests_cost_as_much_as_one(desk, staff, laptop, django_assert_num_queries):  # noqa: F811
    call = caller(desk.sara)
    send(desk.sara, laptop)
    call("GET", "me/requests/")
    with CaptureQueriesContext(connection) as one:
        call("GET", "me/requests/")
    for _ in range(3):
        send(desk.sara, laptop)
    with django_assert_num_queries(len(one)):
        assert len(call("GET", "me/requests/").json()["results"]) == 4


@pytest.mark.fr("FR-04.12")
class TestNamingOneself:
    """A manager who makes himself an approver gives himself access to what others ask for."""

    def grows(self, desk, type, form):  # noqa: F811
        """Save and publish it without a reason. Returns what the person would gain."""
        call = caller(desk.mona)
        saved = call("PATCH", f"request-types/{type.id}/", {"draft": form})
        assert saved.status_code == 200, "a draft gives nothing yet"
        response = call("POST", f"request-types/{type.id}/publish/")
        if response.status_code == 200:
            return []
        assert refusal(response) == (422, "reason_required")
        assert call("POST", f"request-types/{type.id}/publish/", {"reason": "I pay for it"}).status_code == 200
        return [(line["kind"], line["id"], line["label"]) for line in response.json()["details"]["grows"]]

    def test_by_name_or_through_a_group(self, desk, staff):  # noqa: F811
        with changes.change(desk.mona, "test") as ch:
            team = groups.create(ch, name_en="Finance approvers")
            groups.add_member(ch, team, desk.mona)
        line, of_team = ("approves", str(desk.laptop.id), "IT"), {"kind": "group", "id": str(team.id)}
        type = desk.laptop
        assert self.grows(desk, type, with_steps(step("one", person(staff["Huda"]), DEPARTMENT_MANAGER))) == []
        assert self.grows(desk, type, with_steps(step("one", of_team))) == [line]
        assert self.grows(desk, type, with_steps(step("one", of_team), step("two", person(desk.mona)))) == [line]
        assert self.grows(desk, type, with_steps(step("two", person(desk.mona)))) == []


@pytest.mark.fr("FR-03.1")
def test_a_group_that_approves_is_not_deleted(desk, staff):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        team = groups.create(ch, name_en="Finance approvers")
        groups.add_member(ch, team, staff["Huda"])
    grant = give(staff["Adam"], "org_admin", ORG)
    use = {
        "kind": "request_type",
        "place": {"department": str(desk.it.id)},
        "label": "IT",
        "role": "Approves requests",
    }

    def save(*steps, publish=True):
        with changes.change(desk.mona, "test") as ch:
            types.save_draft(ch, desk.laptop, with_steps(*steps))
            if publish:
                types.publish(ch, desk.laptop)

    of_team, of_huda = step("one", {"kind": "group", "id": str(team.id)}), step("one", person(staff["Huda"]))
    call = caller(staff["Adam"])
    for steps, publishes in ((of_team, False), (of_team, True), (of_huda, False)):
        save(steps, publish=publishes)
        response = call("DELETE", f"groups/{team.id}/")
        assert refusal(response) == (409, "group_in_use")
        assert response.json()["details"] == {"uses": [use], "hidden": {}}
    save(of_huda)
    assert call("DELETE", f"groups/{team.id}/").status_code == 204
    take(grant)
