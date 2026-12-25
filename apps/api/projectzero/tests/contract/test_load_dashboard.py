# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
from collections import Counter
from io import StringIO

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import Client

from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.items import load_dashboard, load_seed
from projectzero.items.field_models import Field, FormulaDep, Value
from projectzero.org.models import Department
from projectzero.req.models import Request, RequestType, TypeVersion
from plane.db.models import Issue, Project, ProjectMember, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("speed")]


def seed(*args):
    call_command(
        "pz_load_seed",
        "--people",
        "15",
        "--projects",
        "10",
        "--items",
        "200",
        "--dashboard",
        "--yes",
        *args,
        stdout=StringIO(),
    )


def test_dashboard_fixture_keeps_three_distinct_viewer_scopes_and_computes_every_card(tmp_path):
    path = tmp_path / "smoke.json"
    seed("--signed-in", "1", "--sessions", str(path))
    plan = json.loads(path.read_text())
    assert plan["synthetic"] and plan["slug"] == load_seed.SLUG
    assert plan["size"] == {"people": 15, "projects": 10, "items": 200}
    assert len(plan["fields"]) == 10
    dashboard = plan["dashboard"]
    assert len(dashboard["cards"]) == 12
    assert Counter(card["kind"] for card in dashboard["cards"]) == {
        "number": 3,
        "bar": 3,
        "line": 2,
        "pie": 1,
        "table": 2,
        "progress": 1,
    }
    assert Counter(card["source"] for card in dashboard["cards"]) == {"work_items": 9, "requests": 3}
    specs = [card.spec for card in Card.objects.filter(dashboard_id=dashboard["id"])]
    assert sum("customproperty_" in json.dumps(spec) for spec in specs) == 4
    assert sum(bool(spec["combine"]) for spec in specs) == 2

    background = plan["sessions"][0]
    invites = [viewer["user"] for viewer in dashboard["viewers"]]
    reserved = list(User.objects.filter(email__regex=load_seed.PEOPLE).order_by("email").values_list("pk", flat=True))[
        -3:
    ]
    assert invites == list(map(str, reserved))
    assert background["user"] not in invites
    assert len({viewer["cookie"] for viewer in dashboard["viewers"]} | {background["cookie"]}) == 4
    url = f"/api/pz/dashboards/{dashboard['id']}/"
    client = Client()
    client.cookies[plan["cookie_name"]] = background["cookie"]
    assert client.get(url).status_code == 404

    work = {"member": 40, "manager": 200, "department": 100}
    requests = {"member": 5, "manager": 5, "department": 8}
    assert list(work) == [viewer["role"] for viewer in dashboard["viewers"]]
    for viewer in dashboard["viewers"]:
        role = viewer["role"]
        client.cookies[plan["cookie_name"]] = viewer["cookie"]
        assert client.get(url).status_code == 200
        memberships = ProjectMember.objects.filter(member_id=viewer["user"], is_active=True)
        assert memberships.count() == work[role] // 20
        tier = {"member": 15, "manager": 20, "department": 5}[role]
        assert set(memberships.values_list("role", flat=True)) == {tier}
        assert Request.objects.visible_to(viewer["user"]).count() == requests[role]
        for card in dashboard["cards"]:
            response = client.post(url + f"cards/{card['id']}/data/", {}, content_type="application/json")
            assert response.status_code == 200, card["name"]
            result = response.json()
            assert result["error"] is None and result["total"]["count"] > 0, (role, card["name"], result["error"])
            if card["name"] == "work-items":
                assert result["total"]["count"] == work[role]
            if card["name"] == "requests-by-priority":
                assert result["total"]["count"] == requests[role]

    assert Department.objects.count() == 5
    assert RequestType.objects.count() == TypeVersion.objects.count() == 5
    hours = Field.objects.get(name_en="Load hours")
    formula = Field.objects.get(type="formula")
    assert FormulaDep.objects.filter(formula_field=formula, dep_field=hours).exists()
    assert Value.objects.filter(field=formula).count() == 200
    example = Value.objects.filter(field=hours, value_number__gt=0).first()
    assert Value.objects.get(field=formula, issue=example.issue).value_number == example.value_number * 2

    call_command("pz_load_seed", "--remove", "--yes", stdout=StringIO())
    assert not Dashboard.objects.filter(name_en=load_dashboard.NAME).exists()
    assert not Card.objects.exists()
    assert not Field.objects.filter(name_en__startswith="Load ").exists()
    assert not Department.objects.filter(code__in=load_dashboard.DEPARTMENT_CODES).exists()
    assert not (
        RequestType.objects.exists()
        or TypeVersion.objects.exists()
        or Project.objects.exists()
        or Issue.objects.exists()
    )
    assert not User.objects.filter(email__regex=load_seed.PEOPLE).exists()


def test_dashboard_fixture_refuses_background_sessions_for_reserved_viewers(tmp_path):
    plan = tmp_path / "unsafe.json"
    with pytest.raises(CommandError, match="between 1 and 12"):
        seed("--signed-in", "13", "--sessions", str(plan))
    assert not plan.exists()
    assert not load_seed.is_there()


def test_dashboard_fixture_excludes_other_test_fixtures(make_user, monkeypatch):
    user = make_user("fixture@example.com")
    monkeypatch.setattr(settings, "PZ_LOAD_TEST_FIXTURES", (user.email,), raising=False)
    with pytest.raises(CommandError, match="unrelated accounts"):
        seed()
    assert not load_seed.is_there()
