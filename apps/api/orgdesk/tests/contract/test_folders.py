# SPDX-License-Identifier: AGPL-3.0-only

"""Folders, and putting things into a place and an order."""

import json
import uuid
from types import SimpleNamespace

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.org import access, changes, departments, placement, projector
from orgdesk.org.models import Folder, Grant, ProjectPlace
from orgdesk.req import types
from orgdesk.req.models import RequestType
from orgdesk.tests.desk import ICON, both, caller, desk, refusal  # noqa: F401
from orgdesk.tests.give import ORG, give
from plane.db.models import Project, ProjectMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-03.1")]

NOT_FOUND, FORBIDDEN, INVALID = (404, "not_found"), (403, "forbidden"), (422, "invalid")


@pytest.fixture
def mona(desk):  # noqa: F811
    """Manages IT."""
    return caller(desk.mona)


@pytest.fixture
def nour(make_user):
    """Works here and has no role."""
    return make_user("nour@example.com", display_name="Nour")


@pytest.fixture
def member(desk, make_user):  # noqa: F811
    """Belongs to IT and may change nothing there."""
    member = make_user("adam@example.com", display_name="Adam")
    with changes.automatic():
        desk.it.members.create(user=member)
    return member


@pytest.fixture
def hr(desk):  # noqa: F811
    with changes.change(desk.mona) as ch:
        return departments.create(ch, code="HR", name_en="HR")


@pytest.fixture
def make_folder(desk, mona):  # noqa: F811
    """`make_folder("Support")`: the ID of a new folder in IT."""

    def make(name, name_ar=""):
        made = mona("POST", f"departments/{desk.it.id}/folders/", {"name": {"en": name, "ar": name_ar}})
        assert made.status_code == 201, made.content
        return made.json()["id"]

    return make


@pytest.fixture
def make_project(desk, workspace):  # noqa: F811
    """`make_project("Intranet")`: the ID of a shared project that Mona manages."""

    def make(name, *managers):
        made = Project.objects.create(name=name, identifier=name[:9].upper(), workspace=workspace, network=0)
        for manager in managers or [desk.mona]:
            give(manager, "manager", {"project": made.id})
        return str(made.id)

    return make


def put(call, kind, id, department=None, folder=None, before=None):
    return call(
        "PUT",
        "places/",
        {"kind": kind, "id": str(id), "department": department and str(department), "folder": folder, "before": before},
    )


def inside(call, *path):
    """The names in IT, or in its folder."""
    [nodes] = [there["children"] for there in call("GET", "tree/").json()["departments"] if there["code"] == "IT"]
    for name in path:
        [nodes] = [node["children"] for node in nodes if node["label"] == name]
    return [node["label"] for node in nodes]


def log(action):
    return [
        (entry.target_type, entry.target_id, entry.before, entry.after)
        for entry in AuditEntry.objects.filter(action=action).order_by("id")
    ]


class TestFolders:
    def test_from_first_to_last(self, desk, mona):  # noqa: F811
        made = mona("POST", f"departments/{desk.it.id}/folders/", {"name": {"en": "Support", "ar": "الدعم"}})
        folder = made.json()
        assert made.status_code == 201
        assert folder == {"id": folder["id"], "name": {"en": "Support", "ar": "الدعم", "label": "Support"}}
        address = f"folders/{folder['id']}/"
        assert mona("GET", address).json() == folder
        renamed = mona("PATCH", address, {"name": {"en": "Help", "ar": "الدعم"}})
        assert (renamed.status_code, renamed.json()["name"]["label"]) == (200, "Help")
        assert inside(mona) == ["New laptop", "Help"]
        assert mona("DELETE", address).status_code == 204
        assert inside(mona) == ["New laptop"]
        assert refusal(mona("DELETE", address)) == NOT_FOUND

        entries = AuditEntry.objects.filter(target_id=folder["id"]).order_by("id")
        assert [(each.action, each.actor_id, each.department_id) for each in entries] == [
            (f"folder.{what}", desk.mona.id, desk.it.id) for what in ("created", "renamed", "deleted")
        ]

    def test_names_are_unique_in_the_department(self, desk, mona, hr, make_folder):  # noqa: F811
        address = f"departments/{desk.it.id}/folders/"
        support = make_folder("Support", "الدعم")
        for name in ({"en": "support"}, {"en": "Help", "ar": "الدعم"}):
            taken = mona("POST", address, {"name": name})
            assert refusal(taken) == (409, "name_taken")
        assert taken.json()["message"] == (
            "This department already has a folder called الدعم. Choose a different name."
        )
        assert mona("PATCH", f"folders/{support}/", {"name": {"en": "SUPPORT", "ar": "الدعم"}}).status_code == 200
        plans = make_folder("Plans")
        assert refusal(mona("PATCH", f"folders/{plans}/", {"name": {"en": "Support"}})) == (409, "name_taken")
        assert refusal(mona("POST", address, {"name": {"en": " ", "ar": ""}})) == INVALID
        give(desk.mona, "manager", {"department": hr.id})
        assert mona("POST", f"departments/{hr.id}/folders/", {"name": {"en": "Support"}}).status_code == 201

    def test_what_the_database_refuses(self, desk, make_folder, make_project):  # noqa: F811
        support = make_folder("Support", "الدعم")
        for model, values in [
            (Folder, {"department": desk.it, "name_en": "SUPPORT"}),
            (Folder, {"department": desk.it, "name_en": "X", "name_ar": "الدعم"}),
            (Folder, {"department": desk.it}),
            (ProjectPlace, {"project_id": make_project("A"), "folder_id": support}),
        ]:
            with pytest.raises(IntegrityError), changes.automatic(), transaction.atomic():
                model.objects.create(**values)

    def test_one_that_is_not_empty_stays(self, desk, mona, make_folder, make_project):  # noqa: F811
        support = make_folder("Support")
        intranet = make_project("Intranet")
        assert put(mona, "project", intranet, desk.it.id, support).status_code == 204
        refused = mona("DELETE", f"folders/{support}/")
        assert refusal(refused) == (409, "folder_not_empty")
        assert refused.json()["message"] == (
            "This folder is not empty. Move what is in it to another place first, then delete the folder."
        )
        Project.objects.filter(id=intranet).update(archived_at=timezone.now())
        assert mona("DELETE", f"folders/{support}/").status_code == 204
        place = ProjectPlace.objects.get(project=intranet)
        assert (place.department_id, place.folder_id) == (desk.it.id, None), "an archived project is still of IT"

    def test_one_that_only_looks_empty_stays_too(self, desk, nour, make_folder, make_project):  # noqa: F811
        """Who builds in the department without reading its projects is told why, and nothing about the project."""
        support, secret = make_folder("Support"), make_project("Secret plan")
        with changes.automatic():
            ProjectPlace.objects.create(project_id=secret, department=desk.it, folder_id=support)
        give(nour, ["dept.structure.manage"], {"department": desk.it.id})
        builder = caller(nour)
        assert inside(builder, "Support") == []
        refused = builder("DELETE", f"folders/{support}/")
        assert refusal(refused) == (409, "folder_not_empty")
        assert refused.json()["details"] == {}
        assert refused.json()["message"] == (
            "This folder holds projects or request types that you cannot open, so it cannot be deleted. "
            "Their managers can move them out first."
        )

    def test_who_may(self, desk, mona, nour, member, make_folder, make_project):  # noqa: F811
        """Nothing there for a stranger. Whoever knows the place is told that they may not change it."""
        support = make_folder("Support")
        with changes.automatic():  # a move would be refused: Adam would come to read it
            ProjectPlace.objects.create(
                project_id=make_project("Intranet", desk.mona, desk.omar), department=desk.it, folder_id=support
            )
        name = {"name": {"en": "Mine"}}
        new, known = f"departments/{desk.it.id}/folders/", f"folders/{support}/"
        calls = [("POST", new, name), ("GET", known, None), ("PATCH", known, name), ("DELETE", known, None)]
        unknown = caller(nour)("DELETE", f"folders/{uuid.uuid4()}/")
        for method, address, body in calls:
            answer = caller(nour)(method, address, body)
            assert (answer.status_code, answer.content) == (404, unknown.content), (method, address)
            # Omar may open what is in the folder.
            assert refusal(caller(desk.omar)(method, address, body)) == FORBIDDEN, (method, address)
        assert refusal(caller(member)("POST", new, name)) == FORBIDDEN
        assert refusal(caller(member)("PATCH", known, name)) == FORBIDDEN, "he reads Intranet in it, as all of IT do"
        assert refusal(mona("POST", f"departments/{uuid.uuid4()}/folders/", name)) == NOT_FOUND

        admin = caller(nour)
        give(nour, "admin", ORG)
        assert refusal(admin("POST", new, name)) == NOT_FOUND, "the role opens no department"
        give(nour, ["dept.structure.manage"], {"department": desk.it.id})
        assert admin("POST", new, name).status_code == 201


class TestPlacing:
    @pytest.fixture
    def it(self, desk, mona, make_folder, make_project):  # noqa: F811
        """IT: New laptop, Support, Plans, Intranet, Website."""
        support, plans = make_folder("Support"), make_folder("Plans")
        intranet, website = make_project("Intranet"), make_project("Website")
        for project in (intranet, website):
            assert put(mona, "project", project, desk.it.id).status_code == 204
        return SimpleNamespace(
            id=str(desk.it.id),
            laptop=str(desk.laptop.id),
            support=support,
            plans=plans,
            intranet=intranet,
            website=website,
        )

    def test_order(self, mona, it):
        assert inside(mona) == ["New laptop", "Support", "Plans", "Intranet", "Website"]
        for kind, id, before in [
            ("project", it.website, it.support),
            ("type", it.laptop, None),
            ("folder", it.plans, it.website),
            ("folder", it.support, it.support),
        ]:
            put(mona, kind, id, it.id, before=before)
        assert inside(mona) == ["Plans", "Website", "Support", "Intranet", "New laptop"]
        assert put(mona, "project", it.website, it.id, it.support).status_code == 204
        assert put(mona, "type", it.laptop, it.id, it.support, it.website).status_code == 204
        assert inside(mona) == ["Plans", "Support", "Intranet"]
        assert inside(mona, "Support") == ["New laptop", "Website"]

    def test_what_the_caller_does_not_see_keeps_its_place(self, desk, mona, nour, it, make_project):  # noqa: F811
        secret = make_project("Secret", nour)
        with changes.automatic():
            ProjectPlace.objects.create(project_id=secret, department=desk.it, sort_order=2)
            Folder.objects.filter(id=it.plans).update(sort_order=3)
            ProjectPlace.objects.filter(project=it.intranet).update(sort_order=4)
        assert put(mona, "project", it.intranet, it.id, before=it.plans).status_code == 204
        give(desk.mona, "reader", {"project": secret})
        assert inside(mona) == ["New laptop", "Support", "Secret", "Intranet", "Plans", "Website"]

    def test_the_log_tells_who_moved_what_from_where(self, desk, mona, it):  # noqa: F811
        put(mona, "project", it.intranet, it.id, it.support)
        put(mona, "type", it.laptop, it.id, it.support)
        put(mona, "project", it.intranet)
        top, support = ({"department": it.id, "folder": folder} for folder in (None, it.support))
        nowhere = {"department": None, "folder": None}
        assert log("project.moved")[2:] == [
            ("project", it.intranet, top, support),
            ("project", it.intranet, support, nowhere),
        ]
        assert log("request_type.moved") == [("request_type", it.laptop, top, support)]
        assert AuditEntry.objects.filter(action="project.moved").last().actor_id == desk.mona.id

        put(mona, "folder", it.plans, it.id, before=it.support)
        put(mona, "folder", it.plans, it.id, before=it.support)
        assert log("department.reordered") == [("department", it.id, None, {"moved": {"folder": it.plans}})], (
            "what changes nothing is not recorded"
        )

    def test_what_does_not_fit(self, desk, mona, it, hr, make_folder):  # noqa: F811
        give(desk.mona, "manager", {"department": hr.id})
        theirs = caller(desk.mona)("POST", f"departments/{hr.id}/folders/", {"name": {"en": "Payroll"}}).json()["id"]
        for kind, id, department, folder, before, answer in [
            ("project", it.intranet, None, it.support, None, INVALID),
            ("folder", it.plans, it.id, it.support, None, INVALID),
            ("project", it.intranet, it.id, theirs, None, NOT_FOUND),
            ("project", it.intranet, it.id, str(uuid.uuid4()), None, NOT_FOUND),
            ("project", it.intranet, it.id, None, theirs, INVALID),
            ("project", it.intranet, it.id, it.support, it.plans, INVALID),
            ("project", it.intranet, None, None, it.website, INVALID),
            ("list", it.intranet, it.id, None, None, NOT_FOUND),
            ("type", it.laptop, hr.id, None, None, (422, "type_stays_in_department")),
            ("type", it.laptop, None, None, None, (422, "type_stays_in_department")),
            ("folder", it.plans, hr.id, None, None, (422, "folder_stays_in_department")),
            ("wiki", it.plans, it.id, None, None, INVALID),
            ("project", "x", it.id, None, None, INVALID),
        ]:
            assert refusal(put(mona, kind, id, department, folder, before)) == answer, (kind, id, department, folder)
        assert refusal(mona("PUT", "places/", {"kind": "project", "id": it.intranet})) == INVALID
        assert inside(mona) == ["New laptop", "Support", "Plans", "Intranet", "Website"]

    def test_the_one_function_that_writes_keeps_a_folder_in_its_department(self, desk, it, hr):  # noqa: F811
        place = ProjectPlace.objects.get(project=it.intranet)
        with pytest.raises(ValueError), changes.automatic():
            placement.put(place, hr.id, Folder.objects.get(id=it.support))

    @pytest.mark.fr("FR-04.13")
    def test_what_the_caller_may_not_know_of_does_not_exist(self, desk, mona, nour, it, hr, make_project):  # noqa: F811
        """Wherever its ID is sent, the answer is that for an ID that was made up. A project in IT is never closed to
        the manager of IT (FR-04.15), so the secret one is in HR."""
        secret = make_project("Secret", nour)
        with changes.automatic():
            ProjectPlace.objects.create(project_id=secret, department=hr)
            payroll = Folder.objects.create(department=hr, name_en="Payroll")
        queue = departments.Department.objects.get(id=it.id).queue_project
        give(desk.mona, "manager", {"project": queue.id})
        for hidden in (secret, str(queue.id), str(uuid.uuid4())):
            assert refusal(put(mona, "project", hidden, it.id)) == NOT_FOUND
            assert put(mona, "project", it.intranet, it.id, before=hidden).json() == (
                put(mona, "project", it.intranet, it.id, before=str(uuid.uuid4())).json()
            )
        own = make_project("Own", nour, desk.sara)
        for department, folder in ((it.id, None), (it.id, it.support), (str(uuid.uuid4()), None)):
            assert refusal(put(caller(desk.sara), "project", own, department, folder)) == NOT_FOUND
        # Nour finds HR, because her secret project is in it, but not its folders.
        assert refusal(put(caller(nour), "project", own, hr.id)) == FORBIDDEN
        for folder in (str(payroll.id), str(uuid.uuid4())):
            assert refusal(put(caller(nour), "project", own, hr.id, folder)) == NOT_FOUND

    def test_who_may(self, desk, mona, nour, it, member, hr, make_project):  # noqa: F811
        """To change the order takes the structure of the department, to move a project also the project. Mona
        manages Shared as well, or she would come to it with the move, which is refused until TK-412."""
        shared = make_project("Shared", nour, member, desk.mona)
        assert refusal(put(caller(member), "project", shared, it.id)) == FORBIDDEN, "a member of IT knows it"
        give(nour, ["dept.structure.manage"], {"department": it.id})
        assert put(caller(nour), "project", shared, it.id).status_code == 204

        give(nour, "editor", {"project": it.intranet})
        order = put(caller(nour), "project", it.intranet, it.id, before=it.support)
        assert order.status_code == 204
        for folder, department in ((it.support, it.id), (None, None)):
            assert refusal(put(caller(nour), "project", it.intranet, department, folder)) == FORBIDDEN
        give(desk.mona, "manager", {"department": hr.id})
        assert put(mona, "project", it.intranet, hr.id).status_code == 204

        for kind, id in (("type", it.laptop), ("folder", it.plans)):
            assert refusal(put(caller(desk.omar), kind, id, it.id)) == (FORBIDDEN if kind == "type" else NOT_FOUND)

    @pytest.mark.fr("FR-04.15")
    def test_a_move_gives_nobody_access(self, desk, mona, nour, it, member, make_project):  # noqa: F811
        """Until the preview of TK-412 shows who would come to what, a move that gives access is refused. Between the
        folders of one department nobody gains or loses anything, and not by what becomes of a folder."""
        people = (desk.mona, desk.omar, desk.sara, nour, member)
        shared = make_project("Shared", desk.mona, nour)

        def everything():
            return (
                [access.everything(user.id) for user in people],
                sorted(Grant.objects.values_list("id", "role", "audience", "department", "project", "revoked_at")),
                sorted(ProjectMember.all_objects.values_list("project", "member", "role", "is_active")),
            )

        projector.reconcile()  # Adam joined IT without a change, so his rows in Plane follow now
        before = everything()
        refused = put(mona, "project", shared, it.id)
        assert refusal(refused) == (409, "move_gives_access"), "Adam, a member of IT, would read it"
        assert everything() == before
        for folder in (it.support, it.plans, None):
            assert put(mona, "project", it.intranet, it.id, folder).status_code == 204
            assert put(mona, "type", it.laptop, it.id, folder).status_code == 204
            projector.reconcile()
            assert everything() == before
        assert mona("DELETE", f"folders/{it.support}/").status_code == 204
        for held in before[0]:
            held["folders"].pop(uuid.UUID(it.support), None)
        assert everything() == before, "nothing is gone but the folder itself"
        assert access.can(member.id, "project.read", {"project": it.intranet})
        assert put(mona, "project", it.intranet).status_code == 204, "what is only taken away is not refused"
        assert not access.can(member.id, "project.read", {"project": it.intranet})


class TestNewInAPlace:
    BODY = {"name": "App", "identifier": "APP", "cycle_view": True, "module_view": True, "page_view": True}

    @pytest.fixture
    def create(self):
        def send(user, **where):
            client = Client()
            client.force_login(user)
            body = json.dumps(self.BODY | where)
            return client.post("/api/workspaces/northwind/projects/", body, "application/json")

        return send

    @pytest.fixture(autouse=True)
    def everybody_is_here(self, desk, nour):  # noqa: F811
        projector.reconcile()

    def test_a_project_in_a_folder(self, desk, mona, create, make_folder):  # noqa: F811
        """The manager of the department may, without a role in the organization."""
        support = make_folder("Support")
        made = create(desk.mona, department=str(desk.it.id), folder=support)
        assert (made.status_code, made.json()["member_role"]) == (201, 20)
        project = Project.objects.get(identifier="APP")
        assert (project.cycle_view, project.module_view, project.network) == (True, True, 0)
        assert inside(mona, "Support") == ["App"]
        assert not Grant.objects.filter(project=project).exists(), "she is its Manager through IT already (design 6.7)"
        place = {"department": str(desk.it.id), "folder": support, "kind": "project"}
        assert log("project.created") == [("project", str(project.id), None, place)]
        assert refusal(create(desk.mona)) == FORBIDDEN, "a shared project takes the role in the organization"

    def test_a_list_has_no_cycles_and_modules(self, desk, mona, nour, create):  # noqa: F811
        made = create(desk.mona, department=str(desk.it.id), kind="list")
        assert (made.status_code, made.json()["cycle_view"], made.json()["module_view"]) == (201, False, False)
        project = Project.objects.get(identifier="APP")
        assert (project.cycle_view, project.module_view, project.page_view) == (False, False, True)
        [_, node] = mona("GET", "tree/").json()["departments"][0]["children"]
        assert (node["kind"], node["label"]) == ("list", "App")
        give(nour, "admin", ORG)
        assert create(nour, name="Pool", identifier="POOL", kind="list").status_code == 201
        assert [node["kind"] for node in caller(nour)("GET", "tree/").json()["projects"]] == ["list"]

    def test_a_shared_project_has_no_row(self, nour, create):
        give(nour, "admin", ORG)
        assert create(nour).status_code == 201
        assert not ProjectPlace.objects.exists()

    def test_who_may(self, desk, nour, member, create, hr, make_folder):  # noqa: F811
        support, it = make_folder("Support"), str(desk.it.id)
        assert refusal(create(member, department=it)) == FORBIDDEN
        for department in (it, str(hr.id), str(uuid.uuid4())):
            assert refusal(create(nour, department=department)) == NOT_FOUND
        assert refusal(create(desk.mona, department=it, folder=str(uuid.uuid4()))) == NOT_FOUND
        give(desk.mona, "manager", {"department": hr.id})
        assert refusal(create(desk.mona, department=str(hr.id), folder=support)) == NOT_FOUND
        for wrong in ({"folder": support}, {"department": it, "kind": "wiki"}, {"department": "x"}):
            assert refusal(create(desk.mona, **wrong)) == INVALID
        assert not Project.objects.filter(identifier="APP").exists()
        give(nour, ["org.project.create"], ORG)
        assert refusal(create(nour, department=str(uuid.uuid4()))) == NOT_FOUND
        # That role makes shared projects. One in a department takes the structure of the place (design 6.7).
        assert refusal(create(nour, department=it, folder=support)) == NOT_FOUND
        give(nour, ["dept.structure.manage"], {"folder": support})
        assert create(nour, department=it, folder=support).status_code == 201

    def test_a_request_type_in_a_folder(self, desk, mona, make_folder, hr):  # noqa: F811
        support = make_folder("Support")
        body = {"name": both("Phone"), "icon": ICON}
        address = f"departments/{desk.it.id}/request-types/"
        assert mona("POST", address, body | {"folder": support}).status_code == 201
        assert inside(mona, "Support") == ["Phone"]
        assert mona("POST", address, body | {"name": both("Screen")}).status_code == 201
        assert inside(mona) == ["New laptop", "Support", "Screen"]
        with changes.automatic():
            theirs = Folder.objects.create(department=hr, name_en="Payroll")
        for folder in (theirs.id, uuid.uuid4()):
            assert refusal(mona("POST", address, body | {"folder": str(folder)})) == NOT_FOUND
        assert RequestType.objects.count() == 3

        with changes.change(desk.mona, "test") as ch:
            types.retire(ch, desk.laptop)
        assert put(mona, "folder", support, desk.it.id).status_code == 204
