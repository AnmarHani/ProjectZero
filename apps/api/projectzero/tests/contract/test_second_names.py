# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.core.cache import cache
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from projectzero.items import second_names
from projectzero.items.second_name_models import SecondName
from plane.db.models import Issue, IssueLabel, Label, Project, ProjectMember, State, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("arabic"), pytest.mark.feature("arabic")]

W = "/api/workspaces/northwind/"
MANAGER, MEMBER = 20, 15
THINGS = {"states": {"name": "Shipped", "color": "#000", "group": "started"}, "issue-labels": {"name": "Shipped"}}


@pytest.fixture
def project(workspace):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    return project


@pytest.fixture
def person(make_user, workspace, project):
    """`person(role)(method, address, data)`: a call of somebody with that role in the project, or with none."""

    def make(role=None):
        user = make_user(f"{uuid.uuid4().hex}@example.com")
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=15)
        if role:
            ProjectMember.objects.create(project=project, workspace=workspace, member=user, role=role)
        client = Client()
        client.force_login(user)

        def call(method, address, data=None):
            return getattr(client, method)(W + address, json.dumps(data or {}), content_type="application/json")

        call.get = lambda address: client.get(W + address)
        return call

    return make


@pytest.fixture
def manager(person):
    return person(MANAGER)


@pytest.fixture(params=THINGS)
def kind(request):
    return request.param


@pytest.fixture
def address(project, kind):
    return f"projects/{project.id}/{kind}/"


def made(call, address, kind, **names):
    response = call("post", address, THINGS[kind] | names)
    assert response.status_code in (200, 201), response.content
    return response.json()


def test_everybody_in_the_project_reads_both_names(person, manager, address, kind):
    thing = made(manager, address, kind, name_ar=" تم الشحن ")
    assert (thing["name"], thing["name_ar"]) == ("Shipped", "تم الشحن")
    everywhere = {"states": "states/", "issue-labels": "labels/"}[kind]
    for where in (address, everywhere):
        [found] = [row for row in person(MEMBER).get(where).json() if row["id"] == thing["id"]]
        assert found["name_ar"] == "تم الشحن"
    others = [row for row in manager.get(address).json() if row["id"] != thing["id"]]
    assert all(row["name_ar"] == "" for row in others)


def test_a_manager_changes_it_takes_it_away_and_keeps_it(manager, address, kind):
    thing = made(manager, address, kind, name_ar="تم الشحن")
    one = f"{address}{thing['id']}/"
    assert manager("patch", one, {"name_ar": "أُرسل"}).json()["name_ar"] == "أُرسل"
    # A change that does not name it, such as a drag to another place.
    changed = manager("patch", one, {"name": "Sent"}).json()
    assert (changed["name"], changed["name_ar"]) == ("Sent", "أُرسل")
    assert manager("patch", one, {"name": "Sent", "name_ar": ""}).json()["name_ar"] == ""
    assert not SecondName.objects.exists()


def test_the_only_name_is_the_one_everybody_sees(manager, address, kind):
    thing = made(manager, address, kind, name="", name_ar="تم الشحن")
    assert (thing["name"], thing["name_ar"]) == ("تم الشحن", "")
    changed = manager("patch", f"{address}{thing['id']}/", {"name": " ", "name_ar": "أُرسل"}).json()
    assert (changed["name"], changed["name_ar"]) == ("أُرسل", "")
    assert manager("post", address, THINGS[kind] | {"name": "", "name_ar": " "}).status_code == 400


def test_who_may_not_change_the_name_may_not_change_the_arabic_one(person, manager, address, kind):
    one = f"{address}{made(manager, address, kind)['id']}/"
    member, outsider = person(MEMBER), person()
    refused = member("patch", one, {"name": "Sent"})
    assert member("patch", one, {"name_ar": "أُرسل"}).status_code == refused.status_code == 403
    assert member("post", address, THINGS[kind] | {"name": "New", "name_ar": "جديد"}).status_code == 403
    unknown = one.replace(one.split("/")[1], str(uuid.uuid4()))
    closed, missing = (outsider("patch", where, {"name_ar": "أُرسل"}) for where in (one, unknown))
    assert closed.status_code == missing.status_code == 404
    assert closed.content == missing.content
    assert not SecondName.objects.exists()


def test_one_arabic_name_once_in_a_project(manager, address, kind, workspace):
    model = {"states": State, "issue-labels": Label}[kind]
    first = made(manager, address, kind, name_ar="Shipped ar")
    second = {**THINGS[kind], "name": "Sent", "name_ar": "shipped AR"}
    refused = manager("post", address, second)
    assert (refused.status_code, refused.json()) == (400, {"name_ar": ["NAME_ALREADY_EXISTS"]})
    assert not model.objects.filter(name="Sent").exists()

    other = made(manager, address, kind, name="Sent")
    one = f"{address}{other['id']}/"
    assert manager("patch", one, {"name": "Posted", "name_ar": "Shipped ar"}).status_code == 400
    assert model.objects.get(pk=other["id"]).name == "Sent"
    # Saving the same name again, and one that is free again.
    assert manager("patch", f"{address}{first['id']}/", {"name_ar": "Shipped ar"}).status_code == 200
    assert manager("delete", f"{address}{first['id']}/").status_code == 204
    assert manager("patch", one, {"name_ar": "Shipped ar"}).status_code == 200


def test_a_list_asks_for_the_names_once(manager, address, kind, django_assert_num_queries):
    made(manager, address, kind, name_ar="تم الشحن")
    manager.get(address)  # the first call of a person asks for more
    with CaptureQueriesContext(connection) as one:
        manager.get(address)
    queries = len(one)  # now, because the next call empties the log
    for number in range(3):
        made(manager, address, kind, name=f"More {number}", name_ar=f"المزيد {number}")
    with django_assert_num_queries(queries):
        assert sum(bool(row["name_ar"]) for row in manager.get(address).json()) == 4


def test_the_name_goes_when_the_row_is_deleted_for_good(manager, address, kind, project):
    model = {"states": State, "issue-labels": Label}[kind]
    thing = made(manager, address, kind, name_ar="تم الشحن")
    assert manager("delete", f"{address}{thing['id']}/").status_code == 204
    assert SecondName.objects.count() == 1
    model.all_objects.filter(pk=thing["id"]).delete()  # as Plane's nightly purge does
    assert not SecondName.objects.exists()

    made(manager, address, kind, name="Again", name_ar="مرة أخرى")
    Project.all_objects.filter(pk=project.id).delete()
    assert not SecondName.objects.exists()


def test_the_labels_of_the_workspace_are_read_again_after_a_change(person, manager, project):
    """Plane keeps that list for two hours."""
    cache.clear()
    address, member = f"projects/{project.id}/issue-labels/", person(MEMBER)
    label = made(manager, address, "issue-labels")
    assert [row["name_ar"] for row in member.get("labels/").json()] == [""]
    manager("patch", f"{address}{label['id']}/", {"name_ar": "تم الشحن"})
    assert [row["name_ar"] for row in member.get("labels/").json()] == ["تم الشحن"]


@pytest.mark.parametrize(
    "address", ["projects/{p}/issues/{i}/?", "projects/{p}/issues/list/?issues={i}&", "work-items/WEB-1/?"]
)
def test_an_item_with_its_labels_in_full(manager, project, address):
    """Plane's own web app does not ask for this, but its address can."""
    item = Issue.objects.create(name="Order the chairs", project=project, workspace=project.workspace)
    for name, name_ar in (("Legal", "قانوني"), ("Finance", "")):
        label = Label.objects.create(name=name, project=project, workspace=project.workspace)
        IssueLabel.objects.create(issue=item, label=label, project=project, workspace=project.workspace)
        second_names.put(label, name_ar)
    answer = manager.get(address.format(p=project.id, i=item.id) + "expand=labels,state")
    assert answer.status_code == 200
    body = answer.json()
    [shown] = body if isinstance(body, list) else [body]
    assert {label["name"]: label["name_ar"] for label in shown["labels"]} == {"Legal": "قانوني", "Finance": ""}
