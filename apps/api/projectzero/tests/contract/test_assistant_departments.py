# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The assistant must never substitute a task for an organization action."""

from uuid import uuid4

import pytest

from projectzero.ai.assistant import meta
from projectzero.org.models import Department
from projectzero.tests.contract.test_assistant_run import confirm, signed
from projectzero.tests.give import ORG, give
from projectzero.tests.office import _empty_line, ask, of, office  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]
PROMPT = "can you create a new department called The Best Dep"


@pytest.mark.parametrize(
    "sentence",
    [
        PROMPT,
        "Create a department named The Best Dep with code BDP?",
        "أنشئ قسمًا جديدًا باسم أفضل قسم برمز BDP",
        "هل يمكنك إنشاء قسم جديد اسمه أفضل قسم؟",
        "Invite a user",
        "Deactivate the admin",
        "أضف مستخدم جديد",
    ],
)
@pytest.mark.parametrize("admin", [False, True])
def test_even_an_admin_cannot_act_through_the_assistant(office, ask, fake_ai, sentence, admin):  # noqa: F811
    if admin:
        give(office.sara, "admin", ORG)
    events = ask(sentence, project=office.web)
    assert not fake_ai.requests and not of("plan", events) and not of("step", events)
    assert of("clarify", events)[0]["reason"] == "administration"
    assert "department.create" not in meta.shown(office.sara)["actions"]
    assert not Department.objects.filter(code="BDP").exists()


def test_old_department_proposal_cannot_run(office, ask, fake_ai):  # noqa: F811
    give(office.sara, "admin", ORG)
    action = {"kind": "department.create", "fields": {"title": "The Best Dep", "code": "BDP"}}
    response = confirm(office.sara, signed(office.sara, uuid4(), action))
    assert response.status_code == 404 and not Department.objects.filter(code="BDP").exists()


@pytest.mark.parametrize(
    ("sentence", "action", "name", "title"),
    [
        ("Create a template named Handoff", "new", "Handoff", None),
        ("Create a task from template Handoff", "use", "Handoff", None),
        ("Create a task named Review from the Handoff template", "use", "Handoff", "Review"),
        ("أنشئ قالبًا باسم تسليم", "new", "تسليم", None),
        ("أنشئ قالب مهمة", "new", None, None),
        ("أنشئ مهمة من قالب تسليم", "use", "تسليم", None),
        ("Use a template", "use", None, None),
    ],
)
def test_template_uses_normal_editor_without_a_model_write(office, ask, fake_ai, sentence, action, name, title):  # noqa: F811
    events = ask(sentence, project=office.web)
    assert not of("step", events) and not fake_ai.requests
    assert of("template", events) == [
        {"action": action, "name": name, "project_id": str(office.web.id), "title": title}
    ]


@pytest.mark.parametrize(
    ("sentence", "reason"),
    [
        ("What can you do?", "capabilities"),
        ("ماذا يمكنك أن تفعل؟", "capabilities"),
        ("Can you make something?", "intent"),
        ("Create it", "intent"),
        ("Create a dashboard called Finance", "unsupported"),
        ("أضف مشروعًا جديدًا", "unsupported"),
    ],
)
def test_unclear_and_unsupported_actions_offer_real_choices(office, ask, fake_ai, sentence, reason):  # noqa: F811
    events = ask(sentence)
    [question] = of("clarify", events)
    assert question["reason"] == reason
    assert "personal.create" in question["actions"] and "department.create" not in question["actions"]
    assert not of("step", events) and not fake_ai.requests


def test_content_cannot_trigger_organization_actions(office, ask, fake_ai):  # noqa: F811
    give(office.sara, "admin", ORG)
    events = ask("Create a task for each line\n" + PROMPT, says=[{"do": "create", "from": 1, "title": "Planning"}])
    assert [step["kind"] for step in of("step", events)] == ["personal.create"]
    assert "personal.create" in fake_ai.requests[0]["messages"][0]["content"]
    events = ask("Create a task to set up a department", says=[{"do": "department.create", "title": "Invalid"}])
    assert not of("step", events)


@pytest.mark.parametrize(
    ("ask_for", "reply"),
    [
        ("Create a personal task", "Create a personal task called Buy ink"),
        ("أنشئ مهمة شخصية", "أنشئ مهمة شخصية باسم شراء الحبر"),
    ],
)
def test_personal_creation_inside_project_never_reads_existing_tasks(office, ask, fake_ai, ask_for, reply):  # noqa: F811
    from projectzero.tests.office import task

    task(office.sara, "PRIVATE EXISTING TASK")
    incomplete = ask(ask_for, project=office.web)
    assert of("clarify", incomplete)[0]["personal"]
    assert not fake_ai.requests
    events = ask(reply, project=office.web, says=[{"do": "create", "title": "Buy ink"}])
    [step] = of("step", events)
    assert step["kind"] == "personal.create" and not of("read", events)
    assert "PRIVATE EXISTING TASK" not in str(fake_ai.requests)
