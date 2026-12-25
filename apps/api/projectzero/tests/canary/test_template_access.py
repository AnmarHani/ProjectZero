# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from functools import partial

import pytest

from projectzero.proj.template_models import TemplatePlace
from projectzero.tests.canary.allow import ALLOW
from projectzero.tests.canary.sweep import leaks

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("templates", "security")]


def _offer_to_department(template, department):
    TemplatePlace.objects.filter(template_id=template).update(
        place_type="department", project=None, department_id=department
    )


@pytest.mark.parametrize("in_department", [False, True])
def test_templates_show_published_work_and_drafts_to_the_right_people(canary, ask_all, in_department):
    ids = canary.ids["a"]
    change = partial(_offer_to_department, ids.template_in_project, ids.department) if in_department else None
    answers = ask_all(
        only=lambda person, call: call.method == "GET" and call.route.startswith("api/pz/templates/"),
        change=change,
    )
    assert answers
    assert all(answer.status < 500 for answer in answers.values())
    allowed = ALLOW.copy()
    if in_department:
        # A project manager may read this template via the project but only its department manages it.
        allowed["template_in_project_draft"] = {"member", "manager_of_department_a"}
        # Their project's department is already shown in the tree.
        allowed["department_a"] = ALLOW["department_a"] | ALLOW["item_a"]
    assert leaks(canary, answers, allowed) == {}
    for key in ("template_private", "template_shared", "template_in_project"):
        for part in (key, key + "_draft"):
            markers = {marker for marker, group in canary.markers.items() if group == part}
            assert markers
            for marker in markers:
                readers = {person for (person, _), answer in answers.items() if marker in answer.body}
                assert readers == allowed[part], canary.fields[marker]


def test_project_template_capture_keeps_private_content_out_of_the_payload(canary, clients):
    from projectzero.proj.tpl.capture import from_project

    manager = canary.people["project_manager"]
    payload, left_out, _, _ = from_project(manager.id, canary.project_a.id, people_as_variables=True)
    content = str(payload)
    assert left_out["members"] and payload["variables"]
    assert not any(str(user.id) in content for user in canary.people.values())
    assert canary.item_a.name in content
    private = (
        "comment",
        "page",
        "draft",
        "intake",
        "archived",
        "file",
        "history",
        "client",
        "link address",
    )
    for marker, group in canary.markers.items():
        description = canary.fields[marker]
        if group in ("field_limited", "own_a", "item_b") or any(name in description for name in private):
            assert marker not in content, description
