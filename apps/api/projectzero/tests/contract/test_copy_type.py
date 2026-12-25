# SPDX-License-Identifier: AGPL-3.0-only

"""A new request type that starts as the copy of another one."""

import pytest

from projectzero.org import changes, departments
from projectzero.org.models import Grant
from projectzero.req import types
from projectzero.req.models import RequestType
from projectzero.tests.desk import (  # noqa: F401
    EVERYONE,
    QUESTIONS,
    both,
    caller,
    desk,
    draft,
    person,
    publish,
    refusal,
    staff,
    step,
    with_steps,
)
from projectzero.tests.give import give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("request_types")]

UNKNOWN = "11111111-1111-4111-8111-111111111111"


@pytest.fixture
def hr(workspace):
    with changes.change(workspace.owner) as ch:
        return departments.create(ch, code="HR", name_en="HR")


def copy(user, type, department, **more):
    body = {"name": both("Another laptop"), "department": str(department.id), **more}
    return caller(user)("POST", f"request-types/{type.id}/copy/", body)


def without_ids(form):
    return [
        {**one, "field_id": None, "options": [{**option, "id": None} for option in one["options"]]}
        for section in form["sections"]
        for one in section["questions"]
    ]


def test_a_draft_with_everything_but_the_roles(desk, hr):  # noqa: F811
    give(desk.mona, "manager", {"department": hr.id})
    form = with_steps(step("budget", person(desk.omar))) | {"targets": {"high": {"response": 60}}}
    form["chain"]["steps"][0]["only_when"] = {"key of number__gt": "1500"}
    type = publish(desk.mona, desk.it, form=form, viewers=[person(desk.sara)], admins_can_read=True)
    with changes.change(desk.mona) as ch:
        types.set_help_links(ch, type, [{"title_en": "Rules", "title_ar": "", "url": "https://example.com"}])

    answer = copy(desk.mona, type, hr)
    assert answer.status_code == 201, answer.content
    made, type = RequestType.objects.get(id=answer.json()["id"]), RequestType.objects.get(id=type.id)
    assert (made.state, made.department, made.current_version, made.admins_can_read) == ("draft", hr, None, True)
    assert without_ids(made.draft["form"]) == without_ids(type.draft["form"])
    assert (made.draft["chain"], made.draft["targets"]) == (type.draft["chain"], type.draft["targets"])
    assert types.help_links(made) == types.help_links(type)
    assert not Grant.objects.filter(type=made.id).exists()

    def ids(type):
        rows = types.questions_of(type.draft)
        return {one["field_id"] for one in rows} | {option["id"] for one in rows for option in one["options"]}

    assert None not in ids(made) and not ids(made) & ids(type)


@pytest.mark.feature("security")
def test_only_where_the_person_builds_types(desk, hr, staff):  # noqa: F811
    """Nor does the answer tell whether a department or a type is there."""
    assert copy(desk.mona, desk.laptop, hr).json() == copy(desk.mona, desk.laptop, type("", (), {"id": UNKNOWN})).json()
    before = RequestType.objects.count()
    # Adam builds types in HR and not in IT.
    give(staff["Adam"], "manager", {"department": hr.id})
    hidden = copy(staff["Adam"], desk.laptop, hr)
    unknown = copy(staff["Adam"], type("", (), {"id": UNKNOWN}), hr)
    assert (hidden.status_code, hidden.json()) == (404, unknown.json())
    # Also before a word is said about what is wrong with the body.
    assert caller(staff["Adam"])("POST", f"request-types/{desk.laptop.id}/copy/", {}).status_code == 404
    assert RequestType.objects.count() == before


def test_time_targets_stay_behind_where_the_person_may_not_set_any(desk, hr, staff):  # noqa: F811
    adam = staff["Adam"]
    give(adam, "manager", {"type": desk.laptop.id})
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, desk.laptop, draft(*QUESTIONS) | {"targets": {"high": {"response": 60}}})
    folder = caller(desk.mona)("POST", f"departments/{desk.it.id}/folders/", {"name": both("Devices")})
    assert folder.status_code == 201, folder.content
    give(adam, "manager", {"folder": folder.json()["id"]})
    answer = copy(adam, desk.laptop, desk.it, folder=folder.json()["id"])
    assert answer.status_code == 201, answer.content
    assert "targets" not in RequestType.objects.get(id=answer.json()["id"]).draft
