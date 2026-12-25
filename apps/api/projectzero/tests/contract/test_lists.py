# SPDX-License-Identifier: AGPL-3.0-only

"""Lists: projects for routine and shared tasks, without cycles and modules."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connections
from django.test import Client
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, projector
from projectzero.org.models import ProjectPlace
from projectzero.tests.desk import caller, desk, refusal  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Cycle, Module, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("places")]

BODY = {"name": "Pool", "identifier": "POOL", "cycle_view": True, "module_view": True, "page_view": True}


@pytest.fixture
def nour(make_user):
    """Works here and has no role."""
    return make_user("nour@example.com", display_name="Nour")


@pytest.fixture(autouse=True)
def everybody_is_here(desk, nour):  # noqa: F811
    projector.reconcile()


def create(user, **where):
    client = Client()
    client.force_login(user)
    made = client.post("/api/workspaces/northwind/projects/", json.dumps(BODY | where), "application/json")
    assert made.status_code == 201
    return Project.objects.get(id=made.json()["id"])


def turn(user, project, kind):
    return caller(user)("PUT", f"projects/{project.id}/kind/", {"kind": kind})


def views(project):
    project.refresh_from_db()
    return project.cycle_view, project.module_view


def add_feature(user, project, resource):
    client = Client()
    client.force_login(user)
    url = f"/api/workspaces/northwind/projects/{project.id}/{resource}/"
    return client.post(url, {"name": "Next"}, content_type="application/json")


def kinds():
    return [(entry.before, entry.after) for entry in AuditEntry.objects.filter(action="project.kind_changed")]


def node(user, project):
    tree = caller(user)("GET", "tree/").json()
    nodes = [*tree["projects"], *(child for there in tree["departments"] for child in there["children"])]
    [found] = [each for each in nodes if each["id"] == str(project.id)]
    return found["kind"]


def test_a_list_becomes_a_project(desk):  # noqa: F811
    pool = create(desk.mona, department=str(desk.it.id), kind="list")
    turned = turn(desk.mona, pool, "project")
    assert (turned.status_code, turned.json()) == (200, {"kind": "project"})
    assert views(pool) == (True, True)
    assert node(desk.mona, pool) == "project"
    assert ProjectPlace.objects.get(project=pool).department_id == desk.it.id, "it stays where it was"
    assert kinds() == [({"kind": "list"}, {"kind": "project"})]
    assert turn(desk.mona, pool, "project").status_code == 200
    assert len(kinds()) == 1, "nothing changed the second time"


@pytest.mark.feature("places")
def test_a_project_becomes_a_list_only_without_cycles_and_modules(desk):  # noqa: F811
    pool = create(desk.mona, department=str(desk.it.id))
    with changes.automatic():
        cycle = Cycle.objects.create(name="Sprint", project=pool, workspace=pool.workspace, owned_by=desk.mona)
        module = Module.objects.create(name="Old", project=pool, workspace=pool.workspace, archived_at=timezone.now())
    refused = turn(desk.mona, pool, "list")
    assert refusal(refused) == (409, "has_cycles_or_modules")
    assert refused.json()["details"] == {"cycles": 1, "modules": 1}
    assert "(cycles: 1, modules: 1)" in refused.json()["message"]
    assert (views(pool), node(desk.mona, pool), kinds()) == ((True, True), "project", [])

    cycle.delete()
    module.delete()
    assert turn(desk.mona, pool, "list").json() == {"kind": "list"}
    assert (views(pool), node(desk.mona, pool)) == ((False, False), "list")
    assert kinds() == [({"kind": "project"}, {"kind": "list"})]


def test_a_shared_project_stays_shared(nour):
    give(nour, "admin", ORG)
    pool = create(nour)
    assert not ProjectPlace.objects.filter(project=pool).exists()
    assert turn(nour, pool, "list").status_code == 200
    place = ProjectPlace.objects.get(project=pool)
    assert (place.kind, place.department_id, place.folder_id) == ("list", None, None)
    assert node(nour, pool) == "list"
    assert turn(nour, pool, "project").status_code == 200
    assert (ProjectPlace.objects.get(project=pool).kind, views(pool)) == ("project", (True, True))


def test_only_who_manages_the_project(desk, nour):  # noqa: F811
    pool = create(desk.mona, department=str(desk.it.id), kind="list")
    assert refusal(turn(nour, pool, "project")) == (403, "forbidden")
    missing = caller(desk.mona)("PUT", "projects/00000000-0000-4000-8000-000000000000/kind/", {"kind": "project"})
    assert refusal(missing) == (403, "forbidden"), "the same as a project that is closed to them"
    assert refusal(caller(desk.mona)("PUT", f"projects/{pool.id}/kind/", {"kind": "folder"})) == (422, "invalid")
    assert (views(pool), kinds()) == ((False, False), [])


@pytest.mark.feature("places")
def test_the_settings_of_a_list_keep_cycles_and_modules_off(desk):  # noqa: F811
    client = Client()
    client.force_login(desk.mona)

    def change(project, **body):
        url = f"/api/workspaces/northwind/projects/{project.id}/"
        return client.patch(url, json.dumps(body), "application/json")

    pool = create(desk.mona, department=str(desk.it.id), kind="list")
    changed = change(pool, name="Pool 2", cycle_view=True, module_view=True)
    assert (changed.status_code, changed.json()["name"], views(pool)) == (200, "Pool 2", (False, False))

    web = create(desk.mona, department=str(desk.it.id), name="Web", identifier="WEB")
    assert change(web, cycle_view=False, module_view=False).status_code == 200
    assert views(web) == (False, False), "a project may turn them off"
    assert change(web, cycle_view=True).status_code == 200
    assert views(web) == (True, False)


@pytest.mark.feature("places")
@pytest.mark.parametrize(("resource", "model"), (("cycles", Cycle), ("modules", Module)))
def test_native_features_require_a_project(desk, resource, model):  # noqa: F811
    pool = create(desk.mona, department=str(desk.it.id), kind="list")
    assert refusal(add_feature(desk.mona, pool, resource)) == (409, "list_has_no_cycles_or_modules")
    assert not model.objects.filter(project=pool).exists()

    assert turn(desk.mona, pool, "project").status_code == 200
    made = add_feature(desk.mona, pool, resource)
    assert made.status_code == 201, made.content
    assert model.objects.filter(project=pool).count() == 1
    assert refusal(turn(desk.mona, pool, "list")) == (409, "has_cycles_or_modules")


@pytest.mark.django_db(transaction=True)
def test_convert_and_create_native_cycle_serialize(desk, monkeypatch):  # noqa: F811
    project = create(desk.mona, department=str(desk.it.id))
    barrier = Barrier(2, timeout=15)
    wait_for_others = changes.wait_for_others

    def together():
        # The membership projector re-enters the same lock before the conversion commits.
        if not changes.is_open():
            barrier.wait()
        wait_for_others()

    def convert():
        try:
            return turn(desk.mona, project, "list")
        finally:
            connections.close_all()

    def add():
        try:
            return add_feature(desk.mona, project, "cycles")
        finally:
            connections.close_all()

    monkeypatch.setattr(changes, "wait_for_others", together)
    with ThreadPoolExecutor(2) as workers:
        convert_result = workers.submit(convert)
        add_result = workers.submit(add)
        converted, made = convert_result.result(), add_result.result()
    if converted.status_code == 200:
        assert refusal(made) == (409, "list_has_no_cycles_or_modules")
        assert node(desk.mona, project) == "list" and not Cycle.objects.filter(project=project).exists()
    else:
        assert refusal(converted) == (409, "has_cycles_or_modules")
        assert made.status_code == 201, made.content
        assert node(desk.mona, project) == "project" and Cycle.objects.filter(project=project).count() == 1
