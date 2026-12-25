# SPDX-License-Identifier: AGPL-3.0-only

"""Who finds which place in the tree. Folders and places give nobody access, and they tell nobody of anything."""

import json
from types import SimpleNamespace

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.org import changes, departments
from projectzero.org.models import Department, Folder, ProjectPlace
from projectzero.req import types
from projectzero.req.models import RequestType
from projectzero.req.service import lifecycle
from projectzero.tests.desk import (  # noqa: F401
    ICON,
    ask_approval,
    both,
    caller,
    desk,
    person,
    publish,
    send,
    set_people,
    step,
    write,
)
from projectzero.tests.give import ORG, give, lend, take
from plane.db.models import Issue, Project, ProjectUserProperty

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("departments")]

NOTHING = {"can": [], "departments": [], "projects": []}
LOGO = {"in_use": "emoji", "emoji": {"value": "128187"}}


def tree(user):
    response = caller(user)("GET", "tree/")
    assert response.status_code == 200, response.content
    return response.json()


def outline(nodes):
    """The names alone: `["Intranet", {"Support": ["New laptop"]}]`."""
    return [{node["label"]: outline(node["children"])} if "children" in node else node["label"] for node in nodes]


def seen(user):
    """`({"IT": ["Intranet"]}, ["Office move"])`: what is in the departments, and the shared projects."""
    answer = tree(user)
    return {each["label"]: outline(each["children"]) for each in answer["departments"]}, outline(answer["projects"])


def folder(department, name, name_ar="", **values):
    with changes.automatic():
        return Folder.objects.create(department=department, name_en=name, name_ar=name_ar, **values)


@pytest.fixture
def project(workspace):
    """`project("Intranet", it, support)`: a project in a place, without members."""

    def make(name, department=None, folder=None, kind="project", sort_order=0):
        made = Project.objects.create(
            name=name, identifier=name[:9].upper(), workspace=workspace, network=0, logo_props=LOGO
        )
        if department:
            with changes.automatic():
                ProjectPlace.objects.create(
                    project=made, department=department, folder=folder, kind=kind, sort_order=sort_order
                )
        return made

    return make


@pytest.fixture
def town(desk, project):  # noqa: F811
    """IT with the folders Support and Plans, HR with the folder Payroll, and something in each of them."""
    with changes.change(desk.mona, "test") as ch:
        hr = departments.create(ch, code="HR", name_en="HR", name_ar="الموارد البشرية")
    support, plans = folder(desk.it, "Support", "الدعم", sort_order=1), folder(desk.it, "Plans", sort_order=2)
    RequestType.objects.filter(id=desk.laptop.id).update(folder=support)
    payroll = folder(hr, "Payroll")
    return SimpleNamespace(
        **vars(desk),
        hr=hr,
        support=support,
        plans=plans,
        payroll=payroll,
        intranet=project("Intranet", desk.it, sort_order=3),
        checks=project("Daily checks", desk.it, support, "list"),
        salaries=project("Salaries", hr, payroll),
        move=project("Office move"),
    )


@pytest.fixture
def nour(make_user):
    return make_user("nour@example.com", display_name="Nour")


def join(department, user):
    with changes.automatic():
        department.members.create(user=user)


class TestNobodyLearnsOfAnything:
    """What the person may not know of is not there, and nothing else tells of it."""

    def test_a_stranger_finds_nothing(self, town, nour):
        assert tree(nour) == NOTHING

    def test_requests_open_no_place(self, town, nour):
        """Neither to who asked for something, nor to who was asked to approve it."""
        waiting = ask_approval(town, step("Budget", person(nour)))
        send(town.sara, town.laptop)
        assert waiting.status.standard == "waiting_for_approval"
        assert tree(town.sara) == tree(nour) == NOTHING

    def test_requests_of_their_own_are_not_those_of_the_department(self, town):
        """A member of the department asked it for something. They may open that request, and nothing here counts it."""
        join(town.it, town.sara)
        send(town.sara, town.laptop)
        [it] = tree(town.sara)["departments"]
        assert (it["label"], it["requests"], it["can"]) == ("IT", None, [])
        assert outline(it["children"]) == [{"Support": ["Daily checks"]}, "Intranet"], "the projects and lists of IT"

    def test_the_queue_of_a_department_is_no_project(self, town, nour):
        """Not even to somebody with a role that names it, or if somebody had given it a place."""
        queue = Department.objects.get(id=town.it.id).queue_project
        give(nour, "manager", {"project": queue.id})
        with changes.automatic():
            ProjectPlace.objects.create(project=queue, department=town.it)
        assert tree(nour) == NOTHING
        assert queue.name not in json.dumps(tree(town.mona))
        assert str(queue.id) not in json.dumps(tree(town.mona))

    @pytest.mark.feature("access")
    def test_emergency_access_shows_no_place(self, town, nour, workspace):
        """It opens one item. Where that is, the page of the item does not say either."""
        item = Issue.objects.create(name="Contract", project=town.salaries, workspace=workspace)
        request = send(town.sara, town.laptop)
        for id in (item.id, request.pk):
            lend(nour, id)
        assert tree(nour) == NOTHING
        # Nor does it count for who sees the department for another reason.
        join(town.it, nour)
        assert tree(nour)["departments"][0]["requests"] is None

    @pytest.mark.feature("access")
    def test_a_manager_of_the_department_finds_all_of_it_and_nothing_else(self, town):
        """The role on the department holds on everything in it. Of the other departments they learn nothing."""
        assert seen(town.mona) == ({"IT": [{"Support": ["New laptop", "Daily checks"]}, {"Plans": []}, "Intranet"]}, [])
        assert "Salaries" not in json.dumps(tree(town.mona))

    def test_a_role_that_ended_shows_nothing(self, town, nour):
        grant = give(nour, "editor", {"project": town.intranet.id})
        assert seen(nour) == ({"IT": ["Intranet"]}, [])
        take(grant)
        assert tree(nour) == NOTHING

    def test_a_type_that_is_not_published_stays_with_who_builds_it(self, town):
        with changes.change(town.mona, "test") as ch:
            phone = types.create(ch, town.it, both("Phone"), ICON)
            set_people(ch, phone, resolvers=[person(town.omar)])
        assert "Phone" in json.dumps(tree(town.mona))
        assert "Phone" not in json.dumps(tree(town.omar))

    def test_the_count_is_of_what_the_person_may_open(self, town, nour):
        """Who resolves another type of the same department does not learn how many there are of this one."""
        send(town.sara, town.laptop)
        publish(town.mona, town.it, both("Phone"), resolvers=[person(nour)])
        assert [each["requests"] for each in tree(nour)["departments"]] == [{"open": 0}]
        # What they asked for themselves, under a type that others resolve, is not theirs to do.
        send(nour, town.laptop)
        assert [each["requests"] for each in tree(nour)["departments"]] == [{"open": 0}]
        assert [each["requests"] for each in tree(town.omar)["departments"]] == [{"open": 2}]


class TestWhoSeesWhat:
    def test_the_whole_answer_for_a_manager(self, town):
        give(town.mona, "manager", {"project": town.checks.id})
        send(town.sara, town.laptop)
        answer = tree(town.mona)
        print("\ntree:", json.dumps(answer, ensure_ascii=False))
        adds = ["add_project", "add_list", "add_type"]
        assert answer == {
            "can": [],
            "departments": [
                {
                    "id": str(town.it.id),
                    "code": "IT",
                    "label": "IT",
                    "can": ["add_folder", *adds, "settings", "reorder"],
                    "requests": {"open": 1},
                    "children": [
                        {
                            "kind": "folder",
                            "id": str(town.support.id),
                            "label": "Support",
                            "can": [*adds, "rename", "delete"],
                            "children": [
                                {
                                    "kind": "type",
                                    "id": str(town.laptop.id),
                                    "label": "New laptop",
                                    "can": ["settings", "move"],
                                    "category": "request",
                                    "logo_props": ICON,
                                },
                                {
                                    "kind": "list",
                                    "id": str(town.checks.id),
                                    "label": "Daily checks",
                                    "can": ["settings", "move"],
                                    "code": "DAILY CHE",
                                    "logo_props": LOGO,
                                },
                            ],
                        },
                        {
                            "kind": "folder",
                            "id": str(town.plans.id),
                            "label": "Plans",
                            "can": [*adds, "rename", "delete", "move"],
                            "children": [],
                        },
                        {
                            "kind": "project",
                            "id": str(town.intranet.id),
                            "label": "Intranet",
                            "can": ["settings", "move"],
                            "code": "INTRANET",
                            "logo_props": LOGO,
                        },
                    ],
                }
            ],
            "projects": [],
        }

    @pytest.mark.feature("access")
    def test_a_member_of_the_department(self, town, nour):
        """Reads its projects and lists, by the department's default. A folder that is empty for them is not there."""
        join(town.it, nour)
        [it] = tree(nour)["departments"]
        assert (it["can"], it["requests"], outline(it["children"])) == (
            [],
            None,
            [{"Support": ["Daily checks"]}, "Intranet"],
        )
        assert [node["can"] for node in it["children"]] == [[], []]

    def test_a_resolver(self, town):
        send(town.sara, town.laptop)
        [it] = tree(town.omar)["departments"]
        assert (it["can"], it["requests"]) == ([], {"open": 1})
        assert outline(it["children"]) == [{"Support": ["New laptop"]}]
        support = it["children"][0]
        assert (support["can"], support["children"][0]["can"]) == ([], [])

    def test_a_member_of_one_project_from_outside(self, town, nour):
        """The way to it, and nothing beside it."""
        give(nour, "reader", {"project": town.checks.id})
        assert seen(nour) == ({"IT": [{"Support": ["Daily checks"]}]}, [])
        give(nour, "reader", {"project": town.move.id})
        assert seen(nour) == ({"IT": [{"Support": ["Daily checks"]}]}, ["Office move"])

    @pytest.mark.feature("access")
    def test_an_org_admin_without_another_role(self, town, nour):
        """They find the departments in the settings."""
        give(nour, "admin", ORG)
        assert tree(nour) == {
            "can": ["add_department", "add_folder", "add_project", "add_list"],
            "departments": [],
            "projects": [],
        }
        # In their own department they read what every member reads, and build nothing there.
        join(town.hr, nour)
        [hr] = tree(nour)["departments"]
        assert (hr["can"], hr["requests"]) == ([], None)
        assert outline(hr["children"]) == [{"Payroll": ["Salaries"]}]

    def test_a_person_on_the_list_of_viewers(self, town, nour):
        """They may open every request of the type. The type itself is for those who work on it."""
        publish(town.mona, town.it, both("Phone"), viewers=[person(nour)], resolvers=[person(town.omar)])
        assert seen(nour) == ({"IT": []}, [])
        assert tree(nour)["departments"][0]["requests"] == {"open": 0}

    def test_a_project_is_moved_by_who_manages_it(self, town, nour):
        give(nour, "manager", {"project": town.move.id})
        [move] = tree(nour)["projects"]
        assert move["can"] == ["settings"], "there is no other place where they may put it"
        give(nour, "manager", {"department": town.hr.id})
        [move] = tree(nour)["projects"]
        assert move["can"] == ["settings", "move"]

    def test_each_in_their_language(self, town, make_user):
        huda = make_user("huda@example.com", language="ar")
        give(huda, "manager", {"department": town.it.id})
        assert seen(huda) == (
            {"تقنية المعلومات": [{"الدعم": ["حاسوب جديد", "Daily checks"]}, {"Plans": []}, "Intranet"]},
            [],
        )


class TestWhatIsThere:
    def test_only_requests_that_wait_for_work_count(self, town):
        write(town.sara, town.laptop)
        taken, done = (send(town.sara, town.laptop) for _ in range(2))
        lifecycle.take(town.omar, taken.pk)
        assert tree(town.omar)["departments"][0]["requests"] == {"open": 2}
        lifecycle.take(town.omar, done.pk)
        lifecycle.resolve(town.omar, done.pk)
        assert tree(town.omar)["departments"][0]["requests"] == {"open": 1}
        assert tree(town.mona)["departments"][0]["requests"] == {"open": 1}

    def test_what_is_retired_archived_or_deleted_is_gone(self, town, nour):
        for project in (town.intranet, town.checks, town.move):
            give(nour, "editor", {"project": project.id})
        assert seen(nour) == ({"IT": [{"Support": ["Daily checks"]}, "Intranet"]}, ["Office move"])
        Project.objects.filter(id__in=[town.intranet.id, town.move.id]).update(archived_at=timezone.now())
        Project.objects.filter(id=town.checks.id).update(deleted_at=timezone.now())
        assert tree(nour) == NOTHING
        with changes.change(town.mona, "test") as ch:
            types.retire(ch, town.laptop)
        assert seen(town.omar) == ({"IT": []}, [])
        assert tree(town.omar)["departments"][0]["requests"] == {"open": 0}

    def test_the_order_is_that_of_the_department(self, town, nour, project):
        """Of shared projects everybody has an order of their own, the one that Plane keeps."""
        for placed in (town.intranet, town.checks):
            give(nour, "editor", {"project": placed.id})
        with changes.automatic():
            ProjectPlace.objects.filter(project=town.intranet).update(sort_order=0)
        assert seen(nour)[0] == {"IT": ["Intranet", {"Support": ["Daily checks"]}]}

        for at, shared in enumerate([town.move, project("Alpha"), project("Beta")]):
            give(nour, "editor", {"project": shared.id})
            ProjectUserProperty.objects.filter(user=nour, project=shared).update(sort_order=-at)
        assert seen(nour)[1] == ["Beta", "Alpha", "Office move"]

    def test_costs_the_same_for_any_number_of_places(self, town, project, django_assert_num_queries):
        everything = [town.intranet, town.checks, town.salaries, town.move]
        for each in everything:
            give(town.mona, "editor", {"project": each.id})
        call = caller(town.mona)
        with CaptureQueriesContext(connection) as few:
            assert call("GET", "tree/").status_code == 200
        for number in range(3):
            with changes.change(town.mona, "test") as ch:
                department = departments.create(ch, code=f"D{number}", name_en=f"Department {number}")
            give(town.mona, "manager", {"department": department.id})
            inside = folder(department, "Folder")
            type = publish(town.mona, department, both(f"Type {number}"), resolvers=[person(town.mona)])
            send(town.sara, type)
            for name, place in {"In": inside, "Out": None}.items():
                made = project(f"{name}{number}", department, place)
                give(town.mona, "editor", {"project": made.id})
        with django_assert_num_queries(len(few)):
            found = call("GET", "tree/").json()
        print(f"\n{len(few)} queries")
        assert len(found["departments"]) == 5


def test_only_for_those_who_are_signed_in(client, db):
    assert client.get("/api/pz/tree/").status_code == 401
