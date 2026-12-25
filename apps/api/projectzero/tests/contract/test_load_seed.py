# SPDX-License-Identifier: AGPL-3.0-only

import importlib.util
import json
import os
import stat
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import Client

from projectzero.items import load_seed
from projectzero.items.field_models import Field, Value
from projectzero.org.models import Grant, Person
from projectzero.tests.give import give
from projectzero.tests.office import make_project
from plane.db.models import (
    Issue,
    IssueSequence,
    Project,
    ProjectMember,
    State,
    User,
    WorkspaceMember,
)

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("speed"),
]

SMALL = ("--people", "6", "--projects", "2", "--items", "40")


def seed(*arguments):
    out = StringIO()
    call_command("pz_load_seed", *arguments, stdout=out)
    return out.getvalue()


@pytest.fixture
def ours(workspace, make_user, monkeypatch):
    """What was there before the seed, and must still be there after `--remove`."""
    sara = make_user("sara@example.com")
    monkeypatch.setattr(settings, "PZ_LOAD_TEST_FIXTURES", (workspace.owner.email, sara.email), raising=False)
    project = make_project(workspace, "Website", "WEB")
    give(sara, "editor", {"project": project.id})
    return sara, project


@pytest.fixture
def plan(ours, tmp_path):
    path = tmp_path / "load.json"
    told = seed(*SMALL, "--sessions", str(path), "--signed-in", "3", "--yes")
    assert "delete the file after the test" in told
    return path, json.loads(path.read_text())


def as_seeded(session):
    client = Client()
    client.cookies[settings.SESSION_COOKIE_NAME] = session["cookie"]
    return client


def test_without_yes_it_only_says_what_it_would_make(ours):
    told = seed(*SMALL)
    assert "6 people at @example.org, 2 projects named Load test 01 and on, 40 work items" in told
    assert not User.objects.filter(email__endswith="@example.org").exists()
    assert not load_seed.is_there()


def test_it_makes_people_projects_items_and_a_value_of_every_field(plan):
    people = User.objects.filter(email__endswith="@example.org")
    assert people.count() == 6
    assert Person.objects.filter(user__in=people).count() == 6
    assert WorkspaceMember.objects.filter(member__in=people, is_active=True).count() == 6

    projects = Project.objects.filter(identifier__startswith="LD").order_by("identifier")
    assert [(each.identifier, each.name, each.network) for each in projects] == [
        ("LDAA", "Load test 01", 0),
        ("LDAB", "Load test 02", 0),
    ]
    # Plane's six states each, of which `State.objects` leaves out Triage.
    assert State.objects.filter(project__in=projects).count() == 10
    # Each person works in both projects, with a grant, as any member does.
    assert ProjectMember.objects.filter(project__in=projects, is_active=True).count() == 12
    assert Grant.objects.filter(project__in=projects).count() == 2

    for project in projects:
        items = Issue.objects.filter(project=project)
        assert sorted(items.values_list("sequence_id", flat=True)) == list(range(1, 21))
        assert IssueSequence.objects.filter(project=project).count() == 20
        newest = items.order_by("-created_at").first()
        assert newest.sequence_id == 20

    fields = Field.objects.filter(name_en__startswith="Load ")
    assert sorted(fields.values_list("type", flat=True)) == sorted(kind for kind, _, _ in load_seed.FIELDS)
    assert Value.objects.filter(field__in=fields).count() == 40 * 10


def test_a_second_seed_is_refused(plan):
    with pytest.raises(CommandError, match="already here"):
        seed(*SMALL, "--yes")


def test_the_sessions_open_the_load_test_projects_and_nothing_else(plan, ours):
    path, written = plan
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert (written["slug"], written["cookie_name"], len(written["sessions"])) == (
        "northwind",
        "session-id",
        3,
    )
    assert len(written["fields"]) == 10
    assert sorted(written["field_kinds"]) == sorted(kind for kind, _, _ in load_seed.FIELDS)

    session = written["sessions"][0]
    client = as_seeded(session)
    me = client.get("/api/pz/me/").json()
    project = session["projects"][0]
    assert me["id"] == session["user"]
    assert set(me["permissions"]["projects"]) == {each["id"] for each in session["projects"]}
    base = f"/api/workspaces/northwind/projects/{project['id']}"
    page = client.get(f"{base}/issues/?per_page=50&cursor=50:0:0&order_by=-created_at")
    assert page.status_code == 200
    assert {row["id"] for row in page.json()["results"]} >= set(project["items"][:10])
    item = client.get(f"{base}/issues/{project['items'][0]}/")
    assert item.status_code == 200

    found = client.post(
        "/api/pz/items/values/read/",
        {"ids": project["items"]},
        content_type="application/json",
    )
    assert found.status_code == 200
    values = found.json()["values"]
    assert set(values) == set(project["items"])
    assert all(set(each) == set(written["fields"]) for each in values.values())

    _, website = ours
    assert client.get(f"/api/workspaces/northwind/projects/{website.id}/issues/").status_code in (403, 404)


def test_remove_takes_out_what_the_seed_made_and_nothing_else(plan, ours):
    _, written = plan
    sara, website = ours
    told = seed("--remove")
    assert "This would take out" in told
    assert load_seed.is_there()

    assert seed("--remove", "--yes").strip() == "Took out 6 people, 2 projects and 10 fields."
    assert not User.objects.filter(email__endswith="@example.org").exists()
    assert not Project.all_objects.filter(identifier__startswith="LD").exists()
    assert not Field.objects.filter(name_en__startswith="Load ").exists()
    assert not Issue.all_objects.filter(name__regex=r" \d+$", project__identifier__startswith="LD").exists()
    assert as_seeded(written["sessions"][0]).get("/api/pz/me/").status_code == 401

    assert User.objects.filter(id=sara.id).exists()
    assert ProjectMember.objects.filter(project=website, member=sara, is_active=True).exists()
    assert Grant.objects.filter(project=website).exists()


def test_a_seed_that_stopped_half_way_can_be_taken_out(ours, monkeypatch):
    def stop(*args, **kwargs):
        raise RuntimeError("stopped")

    monkeypatch.setattr(load_seed, "_values", stop)
    with pytest.raises(RuntimeError):
        seed(*SMALL, "--yes")
    assert load_seed.is_there()
    seed("--remove", "--yes")
    assert not load_seed.is_there()
    assert not User.objects.filter(email__endswith="@example.org").exists()


@pytest.mark.parametrize(
    ("number", "code"),
    [
        (0, "LDAA"),
        (1, "LDAB"),
        (25, "LDAZ"),
        (26, "LDBA"),
        (675, "LDZZ"),
        (676, "LDBAA"),
    ],
)
def test_project_codes_are_letters(number, code):
    assert load_seed._code(number) == code


@pytest.fixture(scope="module")
def script():
    repo = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
    spec = importlib.util.spec_from_file_location("load_test", repo / "scripts/projectzero/load_test.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_call_of_the_load_test_is_answered_for_a_seeded_person(plan, script):
    _, written = plan
    session = written["sessions"][0]
    project = session["projects"][0]
    client = as_seeded(session)
    assert len(script.CALLS) == 22
    for call in script.CALLS:
        path = script.address(call, written, session, project, project["items"][0])
        if call.body:
            answer = client.post(path, {"ids": project["items"]}, content_type="application/json")
        else:
            answer = client.get(path)
        assert answer.status_code == 200, (
            call.name,
            answer.status_code,
            answer.content[:200],
        )


def test_the_report_counts_the_95th_percentile_and_failures(script):
    assert script.percentile([], 0.95) is None
    assert script.percentile([0.1] * 19 + [5.0], 0.95) == 0.1
    assert script.percentile([0.1] * 18 + [5.0, 6.0], 0.95) == 5.0

    results = script.Results(counted_from=10)
    results("item", 9, 9.0, 200)  # during the warm-up
    for _ in range(19):
        results("item", 11, 0.2, 200)
    results("item", 11, 1.5, 200)
    summary = results.summary(duration=20)
    row = next(each for each in summary["calls"] if each["call"] == "item")
    assert (row["answered"], row["p95_ms"], row["max_ms"]) == (20, 200, 1500)
    assert (summary["per_second"], summary["within_limit"]) == (1.0, True)

    results("me", 11, 0.1, 502)
    results("me", 11, 0.1, "TimeoutError")
    summary = results.summary(duration=20)
    assert summary["failed"] == 2
    assert not summary["within_limit"]
    options = SimpleNamespace(seconds=20, warm_up=5, pause=1.0)
    told = script.report(summary, options, people=3)
    assert "me failed with 1 x 502, 1 x TimeoutError" in told
    assert "Speed, 95% of answers within 1 s: no." in told
