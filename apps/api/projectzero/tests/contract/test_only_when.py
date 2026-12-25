# SPDX-License-Identifier: AGPL-3.0-only

"""Questions, sections and approval steps that stand under conditions: building, filling in, sending, skipping."""

import pytest

from projectzero.items import values
from projectzero.org import changes, departments
from projectzero.req import service, types
from projectzero.req.models import Assignment, Request
from projectzero.req.service import decide
from projectzero.tests.desk import (  # noqa: F401
    asked,
    both,
    caller,
    desk,
    person,
    publish,
    question,
    refusal,
    staff,
    step,
)
from projectzero.tests.flows import flow, node, settle
from projectzero.tests.give import give
from projectzero.tests.storage import storage, upload  # noqa: F401
from plane.db.models import FileAsset, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("request_types")]

ABOVE = {"price__gt": "1500"}
KINDS = [both("Laptop", "حاسوب"), both("Phone", "هاتف")]


def price(**more):
    config = {"currency": "USD"}
    return question("money", both("Estimated price", "السعر المتوقع"), key="price", config=config, **more)


def section(key, *questions, **more):
    return {"key": key, "title": both(key), "questions": list(questions), **more}


def form(*sections, steps=(), **chain):
    return {"form": {"sections": list(sections)}, "chain": {"steps": list(steps), **chain}}


@pytest.fixture
def order(desk, staff):  # noqa: F811
    """The quote is asked for above 1,500 USD, the case only of a laptop, and Huda approves above 1,500 USD."""
    quote = question("file", both("Quote"), key="quote", required=True, only_when=ABOVE)
    kind = question("dropdown", both("Kind", "النوع"), KINDS, key="kind")
    case = question("text", both("Which case"), key="case", required=True)
    wanted = form(
        section("What", price(), quote, kind),
        section("Extras", case, only_when={"kind__in": "key of Laptop"}),
        steps=[
            {**step("Finance", person(staff["Huda"])), "only_when": ABOVE},
            step("Manager", person(staff["Lina"])),
        ],
    )
    return publish(desk.mona, desk.it, form=wanted, resolvers=[person(desk.omar)])


def ids(type):
    return {one["key"]: one["field_id"] for one in types.questions_of(types.definition(type))}


def option(type, name):
    [kind] = [one for one in types.questions_of(types.definition(type)) if one["key"] == "kind"]
    return next(one["id"] for one in kind["options"] if one["key"] == f"key of {name}")


def stored(request):
    return values.read([request.pk])[request.pk]


def route(user, request):
    stops = caller(user)("GET", f"requests/{request.pk}/").json()["pz"]["route"]
    return [stop for stop in stops if stop["kind"] == "step"]


class TestTheForm:
    def test_a_hidden_answer_is_dropped(self, desk, order, storage):  # noqa: F811
        """Also one that would be refused if it was asked for."""
        fields = ids(order)
        given = {fields["price"]: "100", fields["quote"]: "no file", fields["case"]: "Black"}
        made = caller(desk.sara)("POST", "requests/", {"type": str(order.id), "title": "Phone", "answers": given})
        assert made.status_code == 201, made.content
        request = Request.objects.system("test").get(pk=made.json()["id"])
        assert stored(request) == {fields["price"]: "100.00"}

        # What is needed only of others does not keep it from being sent.
        assert caller(desk.sara)("POST", f"requests/{request.pk}/submit/").status_code == 200

    def test_an_answer_goes_with_the_one_it_depends_on(self, desk, order, storage):  # noqa: F811
        fields, call = ids(order), caller(desk.sara)
        request = service.create_draft(desk.sara, order.id, "Laptop", {fields["price"]: "2000"})
        file = upload(call, storage, request, field_id=fields["quote"]).json()["id"]
        laptop = {fields["kind"]: option(order, "Laptop"), fields["case"]: "Black"}
        assert (
            call("PATCH", f"requests/{request.pk}/", {"answers": {fields["quote"]: file, **laptop}}).status_code == 200
        )
        assert set(stored(request)) == set(fields.values())

        call("PATCH", f"requests/{request.pk}/", {"answers": {fields["price"]: "5", fields["kind"]: None}})
        assert set(stored(request)) == {fields["price"]}
        assert not FileAsset.objects.filter(id=file).exists()

    def test_what_is_asked_is_needed(self, desk, order):  # noqa: F811
        fields = ids(order)
        given = {fields["price"]: "1500.01", fields["kind"]: option(order, "Laptop")}
        request = service.create_draft(desk.sara, order.id, "Laptop", given)
        response = caller(desk.sara)("POST", f"requests/{request.pk}/submit/")
        assert refusal(response) == (422, "invalid_answers")
        assert response.json()["details"]["fields"] == {fields["quote"]: "required", fields["case"]: "required"}

    def test_the_request_shows_what_was_asked(self, desk, order, staff):  # noqa: F811
        fields = ids(order)
        request = service.create_draft(desk.sara, order.id, "Phone", {fields["price"]: "100"})
        service.submit(desk.sara, request.pk)
        shown = caller(desk.sara)("GET", f"requests/{request.pk}/").json()["pz"]["answers"]
        assert [(part["section"], [one["key"] for one in part["items"]]) for part in shown] == [
            ("What", ["price", "kind"])
        ]


class TestSkippedSteps:
    def send(self, desk, type, amount=None):  # noqa: F811
        given = {ids(type)["price"]: amount} if amount else {}
        return service.submit(desk.sara, service.create_draft(desk.sara, type.id, "Phone", given).pk)

    def test_a_step_that_is_not_needed_is_skipped(self, desk, order, staff):  # noqa: F811
        request = self.send(desk, order, "1500")
        first, second = route(desk.sara, request)
        assert (first["state"], first["approvers"], first["decisions"]) == ("skipped", [], [])
        assert first["skip_reason"] == {
            "only_when": {"and": [{"not": ABOVE}]},
            "operands": [
                {
                    "key": "price",
                    "type": "money",
                    "label": "Estimated price",
                    "config": {"currency": "USD"},
                    "options": [],
                }
            ],
        }
        assert (second["state"], second["skip_reason"]) == ("current", None)
        assert [one["display_name"] for one in second["approvers"]] == ["Lina"]
        # Whom nobody asked cannot read it.
        assert caller(staff["Huda"])("GET", f"requests/{request.pk}/").status_code == 404
        assert not Assignment.objects.system("test").filter(approver=staff["Huda"]).exists()

        decide.decide(staff["Lina"], asked(staff["Lina"], request, 2).pk, "approve")
        request.refresh_from_db()
        assert request.status.standard == "open"

    def test_a_later_step_is_passed_over(self, desk, staff):  # noqa: F811
        steps = [step("Manager", person(staff["Lina"])), {**step("Finance", person(staff["Huda"])), "only_when": ABOVE}]
        type = publish(
            desk.mona, desk.it, form=form(section("What", price()), steps=steps), resolvers=[person(desk.omar)]
        )
        request = self.send(desk, type)
        assert [one["state"] for one in route(desk.sara, request)] == ["current", "skipped"]
        assert route(desk.sara, request)[1]["skip_reason"]["only_when"] == {"and": [{"price__isnull": True}]}
        decide.decide(staff["Lina"], asked(staff["Lina"], request).pk, "approve")
        request.refresh_from_db()
        assert request.status.standard == "open"

    def test_the_whole_chain_can_be_skipped(self, desk, staff):  # noqa: F811
        steps = [step("Manager", person(staff["Lina"])), step("Finance", person(staff["Huda"]))]
        wanted = form(section("What", price()), steps=steps, only_when=ABOVE)
        type = publish(desk.mona, desk.it, form=wanted, resolvers=[person(desk.omar)])
        rule = flow(desk.mona, desk.it, node("n1", "request_approved"), node("n2", "stop"))
        cheap, dear = self.send(desk, type, "5"), self.send(desk, type, "5000")
        assert (cheap.status.standard, dear.status.standard) == ("open", "waiting_for_approval")
        # Nobody approved the first one, so nobody says so.
        settle()
        approved = Notification.objects.filter(receiver=desk.sara, data__pz__kind="request.approved")
        assert not rule.flow_runs.exists() and not approved.exists()
        decide.decide(staff["Lina"], asked(staff["Lina"], dear).pk, "approve")
        decide.decide(staff["Huda"], asked(staff["Huda"], dear, 2).pk, "approve")
        settle()
        assert [run.issue_id for run in rule.flow_runs.all()] == [dear.pk] and approved.count() == 1

    def test_other_answers_ask_other_people(self, desk, order, staff, storage):  # noqa: F811
        """After it was sent back, the steps are worked out again."""
        request = self.send(desk, order, "100")
        decide.decide(staff["Lina"], asked(staff["Lina"], request, 2).pk, "send_back", "Is it not more?")
        call, fields = caller(desk.sara), ids(order)
        assert call("PATCH", f"requests/{request.pk}/", {"answers": {fields["price"]: "2000"}}).status_code == 200
        # The quote is asked for now.
        assert refusal(call("POST", f"requests/{request.pk}/resubmit/")) == (422, "invalid_answers")
        file = upload(call, storage, request, field_id=fields["quote"]).json()["id"]
        call("PATCH", f"requests/{request.pk}/", {"answers": {fields["quote"]: file}})
        assert call("POST", f"requests/{request.pk}/resubmit/").status_code == 200
        assert [one["state"] for one in route(desk.sara, request)] == ["current", "not_started"]
        assert caller(staff["Huda"])("GET", f"requests/{request.pk}/").status_code == 200

    def test_the_department_of_the_requester_stays_with_them(self, desk, staff, workspace):  # noqa: F811
        """Omar resolves the request. In which departments Sara is, and that there is a Mergers, is not for Omar."""
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="People")
            secret = departments.create(ch, code="MA", name_en="Mergers")
        give(workspace.owner, "manager", {"department": hr.id})
        with changes.change(workspace.owner) as ch:
            departments.add_member(ch, hr, desk.sara)

        def reason(reader, *asked_for):
            only = {"not": {"@department__in": ",".join(str(one.id) for one in asked_for)}}
            steps = [{**step("Finance", person(staff["Huda"])), "only_when": only}]
            wanted = form(section("What", price()), steps=steps)
            type = publish(desk.mona, desk.it, form=wanted, resolvers=[person(desk.omar)])
            [skipped] = route(reader, self.send(desk, type))
            assert skipped["state"] == "skipped"
            return skipped["skip_reason"]

        assert reason(desk.omar, hr) is None
        assert reason(desk.sara, hr)["operands"][0]["options"] == [{"id": str(hr.id), "label": "People"}]
        assert reason(desk.sara, hr, secret) is None

    def test_the_name_of_a_department_is_for_those_who_know_it(self, desk, staff, workspace):  # noqa: F811
        with changes.change(workspace.owner) as ch:
            secret = departments.create(ch, code="MA", name_en="Mergers")
        only = {"not": {"team__in": str(secret.id)}}
        team = question("department", both("For which department"), key="team")
        wanted = form(
            section("What", team, question("text", both("Why"), key="why", only_when={"team__in": str(secret.id)})),
            steps=[{**step("Finance", person(staff["Huda"])), "only_when": only}],
        )
        type = publish(desk.mona, desk.it, form=wanted, resolvers=[person(desk.omar)])
        shown = caller(desk.sara)("GET", f"portal/types/{type.id}/")
        assert str(secret.id) not in shown.content.decode()
        request = service.create_draft(desk.sara, type.id, "Phone")
        values.set(
            request.pk,
            {ids(type)["team"]: str(secret.id)},
            types.questions_of(types.definition(type)),
            check_required=False,
        )
        service.submit(desk.sara, request.pk)
        for one in (desk.omar, desk.sara):
            read = caller(one)("GET", f"requests/{request.pk}/").json()["pz"]["route"]
            assert "Mergers" not in str(read)
            assert next(stop for stop in read if stop["kind"] == "step")["skip_reason"] is None


class TestBuilding:
    @pytest.fixture
    def address(self, desk):  # noqa: F811
        return f"request-types/{desk.laptop.id}/"

    def test_conditions_are_kept(self, desk, address):  # noqa: F811
        why = question("text", both("Why"), key="why")
        steps = [{**step("Finance", person(desk.omar)), "only_when": ABOVE}]
        wanted = form(
            section("What", price(), {**why, "only_when": ABOVE}),
            section("More", question("date", both("When"), key="when", only_when=None), only_when=ABOVE),
            steps=steps,
            only_when={"price__isnull": False},
        )
        call = caller(desk.mona)
        saved = call("PATCH", address, {"draft": wanted})
        assert saved.status_code == 200, saved.content
        kept = saved.json()["draft"]
        first, second = kept["form"]["sections"]
        assert (
            first["questions"][1]["only_when"] == second["only_when"] == kept["chain"]["steps"][0]["only_when"] == ABOVE
        )
        assert kept["chain"]["only_when"] == {"price__isnull": False}
        # None is as if it was never there, so that it is no change.
        assert "only_when" not in second["questions"][0]
        assert call("POST", f"{address}publish/", {"reason": "test"}).status_code == 200

    @pytest.mark.parametrize("bad", [{"price__gt": 5}, {"and": []}, [ABOVE], "price", {"price": "5"}])
    def test_only_a_tree_is_kept(self, desk, address, bad):  # noqa: F811
        wanted = form(
            section("What", price(only_when=bad), only_when=bad),
            steps=[{**step("Finance", person(desk.omar)), "only_when": bad}],
            only_when=bad,
        )
        response = caller(desk.mona)("PATCH", address, {"draft": wanted})
        assert refusal(response) == (422, "invalid_draft")
        assert response.json()["details"]["problems"] == [
            *({"code": "bad_condition", "key": key} for key in ("What", "price", "step Finance")),
            {"code": "bad_condition"},
        ]

    def test_publishing_names_what_a_condition_asks_about(self, desk, address):  # noqa: F811
        early = question("text", both("Early"), key="early", only_when={"and": [ABOVE, {"price__lt": "9000"}]})
        wanted = form(
            section("What", early, price(), only_when={"gone__isnull": True}),
            steps=[{**step("Finance", person(desk.omar)), "only_when": {"price__icontains": "5"}}],
            only_when={"kind__in": "x"},
        )
        call = caller(desk.mona)
        assert call("PATCH", address, {"draft": wanted}).status_code == 200
        response = call("POST", f"{address}publish/", {"reason": "test"})
        assert refusal(response) == (422, "cannot_publish")
        assert response.json()["details"]["problems"] == [
            {"code": "operand_gone", "key": "What", "operand": "gone"},
            {"code": "operand_later", "key": "early", "operand": "price"},
            {"code": "operand_gone", "operand": "kind"},
            {"code": "operand_type_changed", "key": "step Finance", "operand": "price"},
        ]


def test_the_form_tells_the_browser_what_to_ask(desk, order, workspace):  # noqa: F811
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="People")
    wanted = form(
        section("What", price(), question("text", both("Why"), key="why", only_when={"@department__in": str(hr.id)})),
        steps=[{**step("Finance", person(desk.omar)), "only_when": ABOVE}],
        only_when={"@department__isnull": True},
    )
    type = publish(desk.mona, desk.it, form=wanted, resolvers=[person(desk.omar)])
    shown = caller(desk.sara)("GET", f"portal/types/{type.id}/").json()
    assert shown["form"]["sections"][0]["questions"][1]["only_when"] == {"or": []}
    assert shown["steps"][0]["only_when"] == {"and": [{"and": []}, ABOVE]}
    assert shown["form"]["calendar"].keys() == {"today", "timezone", "week_starts"}
    assert str(hr.id) not in str(shown)
