# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from io import StringIO

import pytest
from django.core.management import call_command, CommandError
from django.db import connection

from projectzero.items import load_seed
from projectzero.items.management.commands import pz_load_seed
from projectzero.org import projector
from projectzero.org.models import Grant
from plane.db.models import Issue, IssueComment, IssueLabel, Project, ProjectMember, User

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("speed")]


def seed(*args):
    call_command(
        "pz_load_seed", "--people", "5", "--projects", "3", "--items", "200", "--yes", *args, stdout=StringIO()
    )


def test_seed_is_synthetic_and_running_twice_cannot_duplicate_it(monkeypatch):
    monkeypatch.setattr(load_seed, "EXTRAS", [])
    seen = []

    @pz_load_seed.register_extra
    def check(result):
        seen.append((len(result.people), len(result.projects)))

    seed()
    assert seen == [(5, 3)]
    assert User.objects.filter(is_bot=False).count() == 5
    assert not User.objects.exclude(email__endswith="@example.org").exists()
    assert Project.objects.count() == 3
    assert Issue.objects.count() == IssueLabel.objects.count() == IssueComment.objects.count() == 200
    assert not any(user.has_usable_password() for user in User.objects.all())
    with pytest.raises(CommandError, match="already here"):
        seed()
    assert Issue.objects.count() == 200 and seen == [(5, 3)]
    members = ProjectMember.objects.filter(is_active=True)
    before = set(members.values_list("pk", "member_id", "project_id", "role"))
    assert len(before) == 15
    for _, person, project, _ in before:
        assert Grant.objects.filter(project_id=project, revoked_at=None, audience__entries__user_id=person).exists()
    projector.reconcile()
    assert before == set(members.values_list("pk", "member_id", "project_id", "role"))


def test_refuses_unknown_accounts_even_in_a_test_database(make_user):
    make_user("unrelated@example.org")
    for args in ((), ("--remove",), ("--force",)):
        with pytest.raises(CommandError, match="unrelated accounts"):
            seed(*args)
    assert User.objects.count() == 1 and not Project.objects.exists()


def test_refuses_a_non_disposable_database_before_looking_at_people(monkeypatch):
    monkeypatch.setitem(connection.settings_dict, "NAME", "plane")
    for args in ((), ("--remove",)):
        with pytest.raises(CommandError, match="disposable load database"):
            seed(*args)


def test_replay_rejects_other_hosts_and_its_calls_reach_seeded_data(tmp_path, monkeypatch):
    import json
    import os
    from pathlib import Path

    from django.test import Client

    repo = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
    monkeypatch.syspath_prepend(str(repo / "scripts/projectzero"))
    import load_replay as replay

    path = tmp_path / "load.json"
    seed("--sessions", str(path), "--signed-in", "2")
    plan = json.loads(path.read_text())
    replay.validate("http://127.0.0.1:8080", plan, 2)
    for address in ("https://example.org", "http://127.0.0.1:8000@elsewhere:8000", "http://localhost:8000"):
        with pytest.raises(ValueError):
            replay.validate(address, plan, 2)
    with pytest.raises(ValueError):
        replay.validate("http://127.0.0.1:8080", plan | {"slug": "another"}, 2)
    client = Client(enforce_csrf_checks=True)
    session = plan["sessions"][0]
    client.cookies[plan["cookie_name"]] = session["cookie"]
    account = client.get("/api/users/me/").json()
    assert account["id"] == session["user"] and account["email"].endswith("@example.org")
    token = client.get("/auth/get-csrf-token/").json()["csrf_token"]
    project = session["projects"][0]
    assert len(replay.CALLS) == 22
    from types import SimpleNamespace

    person = replay.Person(0, plan, session, SimpleNamespace(base="http://127.0.0.1:8080"), 0, None)
    for call in replay.CALLS:
        url = replay.base.address(call, plan, session, project, project["items"][0])
        body = person.body_for(call, project)
        response = client.generic(
            call.method, url, json.dumps(body) if body else "", content_type="application/json", HTTP_X_CSRFTOKEN=token
        )
        assert response.status_code == {"edit": 204, "create": 201}.get(call.name, 200), (
            call.name,
            response.status_code,
            response.content[:150],
        )
