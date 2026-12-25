# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixture)

"""The assistant's internal POST goes through the same gate and view as a direct request."""

import pytest
from crum import impersonate
from django.db import transaction
from django.test import Client, RequestFactory

from projectzero.core import by_token
from projectzero.core.after_commit import tasks_after_commit
from projectzero.items.personal_models import PersonalTask
from projectzero.org.gate import inner
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Cycle, CycleIssue, Issue, Module, ModuleIssue

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("assistant")]


def _compare(user, path, data, rows, *, origin="http://testserver"):
    browser = Client(HTTP_ORIGIN=origin)
    browser.force_login(user)
    with transaction.atomic(), tasks_after_commit():
        direct = browser.post(path, data, content_type="application/json")
        saved = list(rows())
        transaction.set_rollback(True)
    request = RequestFactory().post("/api/pz/assistant/run/", HTTP_ORIGIN=origin)
    request.user, request.session, request.pz_signed_in_by = user, browser.session, by_token.SESSION
    with impersonate(user), transaction.atomic(), tasks_after_commit():
        status, answer = inner.call(request, "POST", path, data)
        assert status == direct.status_code
        if status >= 400:
            assert answer == direct.json()
        assert list(rows()) == saved
    return status


@pytest.mark.parametrize("actor,expected", [("sara", 201), ("vera", 403), ("outsider", 404)])
def test_project_writes_match_the_gate(office, make_user, actor, expected):
    web = office.web
    user = make_user("outside@example.org") if actor == "outsider" else getattr(office, actor)
    base = f"/api/workspaces/northwind/projects/{web.id}/"
    status = _compare(
        user, base + "issues/", {"name": "One"}, lambda: Issue.objects.values_list("name", "state_id", "created_by_id")
    )
    assert status == expected
    item = Issue.objects.create(project=web, name="Two", state=web.states["unstarted"])
    cycle = Cycle.objects.create(name="July", workspace=office.workspace, owned_by=office.sara, project=web)
    module = Module.objects.create(name="Launch", workspace=office.workspace, project=web)
    for path, data, rows in (
        (
            f"cycles/{cycle.id}/cycle-issues/",
            {"issues": [str(item.id)]},
            lambda: CycleIssue.objects.values_list("cycle_id", "issue_id"),
        ),
        (
            f"issues/{item.id}/modules/",
            {"modules": [str(module.id)], "removed_modules": []},
            lambda: ModuleIssue.objects.values_list("module_id", "issue_id"),
        ),
    ):
        status = _compare(user, base + path, data, rows)
        assert status < 300 if expected == 201 else status == expected


@pytest.mark.parametrize("origin,expected", [("http://testserver", 201), ("https://elsewhere.invalid", 403)])
def test_personal_tasks_keep_the_callers_origin(office, origin, expected):
    status = _compare(
        office.sara,
        "/api/pz/me/personal-tasks/",
        {"title": "Private notes"},
        lambda: PersonalTask.objects.of(office.sara.id).values_list("title", flat=True),
        origin=origin,
    )
    assert status == expected


def test_unknown_and_disabled_addresses_are_closed(office):
    request = RequestFactory().post("/api/pz/assistant/run/")
    request.user, request.pz_signed_in_by = office.sara, by_token.SESSION
    for path in ("/api/pz/no-such-address/", "/api/users/api-tokens/"):
        status, answer = inner.call(request, "POST", path)
        assert (status, answer["code"]) == (404, "not_found")
