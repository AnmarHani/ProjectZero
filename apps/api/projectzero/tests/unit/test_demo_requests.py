# SPDX-License-Identifier: AGPL-3.0-only

import re
import uuid
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.test import Client, RequestFactory

from projectzero.core.errors import not_found_response
from projectzero.org.models import Department, Grant
from projectzero.req import service, types
from projectzero.req.models import RequestType, TypeVersion
from projectzero.tests.desk import caller
from projectzero.tests.tokens import every_address, program_client
from plane.db.models import Project

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("request_types")]


@pytest.fixture
def mona(workspace, make_user):
    return make_user("mona@example.com", display_name="Mona")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com", display_name="Omar")


def demo(*arguments):
    out = StringIO()
    call_command("pz_demo_requests", *arguments, stdout=out)
    return out.getvalue()


def test_makes_a_department_with_a_type_that_everyone_may_send(mona, omar, make_user):
    told = demo("--manager", "Mona@Example.com", "--resolver", "omar@example.com", "--yes")
    assert "press New work item and choose Access to a system." in told
    desk, type = Department.objects.get(), RequestType.objects.get()
    assert (desk.code, desk.name_en, desk.queue_project.identifier) == ("DEMO", "Demo desk", "DEMO")
    assert set(desk.members.values_list("user", flat=True)) == {mona.id, omar.id}
    assert set(Grant.objects.values_list("role__key", "audience__entries__user")) == {
        ("manager", mona.id),
        ("resolver", omar.id),
        ("requester", None),
        ("reader", None),
    }, "and the department's default, which names no person"
    assert (type.state, type.current_version.number, types.resolvers(type)) == ("published", 1, {mona.id, omar.id})

    questions = types.questions_of(types.definition(type))
    assert [(each["type"], each["required"]) for each in questions] == [
        ("dropdown", True),
        ("long_text", True),
        ("date", False),
        ("checkbox", False),
    ]
    assert len(questions[0]["options"]) == 3
    sara = make_user("sara@example.com")
    answers = {questions[0]["field_id"]: questions[0]["options"][0]["id"], questions[1]["field_id"]: "For the audit"}
    request = service.create_draft(sara, type.id, "Access for Sara", answers)
    assert service.submit(sara, request.pk).status.standard == "open"

    assert demo("--manager", "mona@example.com", "--yes") == "Demo desk already exists.\n"
    assert (Department.objects.count(), TypeVersion.objects.count(), Grant.objects.count()) == (1, 1, 4)


def test_the_manager_resolves_if_nobody_else_is_named(mona):
    demo("--manager", "mona@example.com", "--yes")
    assert types.resolvers(RequestType.objects.get()) == {mona.id}
    assert Grant.objects.count() == 4


def test_writes_nothing_unless_it_can_and_is_told_to(mona, omar, make_user, workspace):
    with pytest.raises(CommandError, match="--manager"):
        demo("--approver", "mona@example.com", "--yes")
    make_user("gone@example.com", is_active=False)
    told = demo("--manager", "mona@example.com", "--resolver", "omar@example.com")
    assert "mona@example.com" in told and "omar@example.com" in told and "--yes" in told
    for resolver in ("nobody@example.com", "gone@example.com"):
        with pytest.raises(CommandError, match=resolver):
            demo("--manager", "mona@example.com", "--resolver", resolver, "--yes")
    Project.objects.create(name="Demo", identifier="DEMO", network=0, workspace=workspace)
    with pytest.raises(CommandError, match="DEMO"):
        demo("--manager", "mona@example.com", "--yes")
    assert not Department.objects.exists() and not Grant.objects.exists() and not RequestType.objects.exists()


@pytest.mark.feature("approvals")
@pytest.mark.parametrize("at_once", [True, False])
def test_adds_two_approval_steps_as_the_next_version(mona, omar, at_once):
    new, steps = ("--manager", "mona@example.com"), ("--approver", "omar@example.com")
    if at_once:
        demo(*new, *steps, "--yes")
    else:
        demo(*new, "--yes")
        assert "two approval steps" in demo(*steps)
        assert TypeVersion.objects.count() == 1, "it was not told to"
        demo(*steps, "--yes")
    type = RequestType.objects.get()
    assert type.current_version.number == 2
    assert [(step["rule"], step["approvers"]) for step in types.definition(type)["chain"]["steps"]] == [
        ("any", [{"kind": "role", "role": "department_manager"}]),
        ("any", [{"kind": "person", "id": str(omar.id)}]),
    ]
    assert demo(*steps, "--yes") == "Demo desk already exists.\n"
    assert TypeVersion.objects.count() == 2


@pytest.mark.feature("access")
def test_others_find_neither_the_type_nor_the_queue(mona, make_user):
    demo("--manager", "mona@example.com", "--yes")
    queue, type = Department.objects.get().queue_project, RequestType.objects.get()
    unknown = 404, not_found_response(RequestFactory().get("/")).content
    sara = make_user("sara@example.com")
    response = caller(sara)("GET", f"request-types/{type.id}/")
    assert (response.status_code, response.content) == unknown

    client = Client(raise_request_exception=False)
    client.force_login(sara)
    program = program_client(sara)
    known, different = {"slug": "northwind", "project_id": queue.id}, set()
    addresses = [each for each in every_address() if "<uuid:project_id>" in each[1]]
    for method, _, pattern, by_program in addresses:
        address = "/" + re.sub(r"<(?:\w+:)?(\w+)>", lambda match: str(known.get(match[1], uuid.uuid4())), pattern)
        response = (program if by_program else client).generic(method, address, "{}", "application/json")
        if (response.status_code, response.content) != unknown:
            different.add((method, pattern))
    assert addresses and different == set()
