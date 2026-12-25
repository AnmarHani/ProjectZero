# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import pytest
from crum import impersonate
from django.core.management import CommandError, call_command
from django.test import Client

from projectzero.core import hooks
from projectzero.core.errors import Conflict, NotFound
from projectzero.core.models import OrgSettings
from projectzero.org import changes, departments, teams
from projectzero.org.access import places
from projectzero.org.models import Department
from projectzero.req import queues
from projectzero.req.models import Status
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, Project, ProjectIdentifier, ProjectMember, State

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("access")]


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com")


@pytest.fixture
def department(sara):
    with changes.change(sara) as ch:
        return departments.create(ch, code="IT", name_en="Information technology", name_ar="تقنية المعلومات")


@pytest.fixture
def older():
    """`older("IT")`: a department from before there were queues."""

    def make(code):
        with changes.automatic():
            return Department.objects.create(code=code, name_ar="قسم")

    return make


def project_of(identifier, workspace):
    return Project.objects.create(name=identifier, identifier=identifier, workspace=workspace, network=0)


class TestQueue:
    def test_is_there_when_the_change_that_makes_the_department_ends(self, department, workspace):
        department.refresh_from_db()
        queue = department.queue_project
        assert (queue.identifier, queue.name, queue.workspace) == ("IT", "Information technology (IT)", workspace)
        assert (queue.network, queue.created_by) == (0, workspace.owner)
        assert {queue.cycle_view, queue.module_view, queue.issue_views_view, queue.page_view, queue.intake_view} == {
            False
        }
        assert ProjectIdentifier.objects.get(project=queue).name == "IT"
        assert not ProjectMember.all_objects.exists()

    def test_is_made_once(self, department, sara):
        with changes.change(sara):
            first = queues.ensure(department)
            # A copy that was read before the queue was there.
            assert queues.ensure(Department(id=department.id, code="IT", name_en="IT")) == first
        assert Project.objects.get() == first
        assert (State.objects.count(), Status.objects.count()) == (10, 10)

    def test_belongs_to_the_system_and_has_the_time_zone_of_the_organization(self, workspace, sara):
        OrgSettings.objects.filter(pk=OrgSettings.get().pk).update(timezone="Asia/Riyadh")
        with impersonate(sara), changes.change(sara) as ch:
            departments.create(ch, code="HR", name_ar="الموارد البشرية")
        queue = Project.objects.get()
        assert (queue.name, queue.timezone) == ("الموارد البشرية (HR)", "Asia/Riyadh")
        rows = [queue, queue.project_identifier, *State.objects.all()]
        assert {row.created_by for row in rows} == {workspace.owner}

    def test_and_a_project_may_be_called_the_same(self, department, sara, workspace):
        project_of("IT2", workspace)
        for code in ("HR", "IT3"):
            with changes.change(sara) as ch:
                departments.create(ch, code=code, name_en="IT2")
        assert Project.objects.count() == 4

    def test_is_made_only_inside_a_change(self, older, workspace):
        with pytest.raises(RuntimeError):
            queues.ensure(older("IT"))
        assert not Project.objects.exists()

    def test_waits_for_the_workspace(self, make_user):
        with changes.change(make_user("omar@example.com")) as ch:
            departments.create(ch, code="IT", name_en="IT")
        assert Department.objects.get().queue_project is None


@pytest.mark.feature("queue")
def test_the_ten_statuses(department):
    found = Status.objects.filter(department=department).order_by("position")
    assert list(found.values_list("standard", "state__group", "state__name", "name_en", "name_ar", "is_system")) == [
        ("draft", "backlog", "Draft", "Draft", "مسودة", True),
        ("waiting_for_approval", "backlog", *["Waiting for approval"] * 2, "بانتظار الموافقة", True),
        ("changes_requested", "backlog", *["Changes requested"] * 2, "مطلوب تعديل", True),
        ("open", "unstarted", "Open", "Open", "مفتوح", True),
        ("in_progress", "started", "In progress", "In progress", "قيد التنفيذ", True),
        ("waiting_for_requester", "started", *["Waiting for requester"] * 2, "بانتظار مقدّم الطلب", True),
        ("resolved", "completed", "Resolved", "Resolved", "تم الحل", True),
        ("closed", "completed", "Closed", "Closed", "مغلق", True),
        ("rejected", "cancelled", "Rejected", "Rejected", "مرفوض", True),
        ("cancelled", "cancelled", "Cancelled", "Cancelled", "ملغى", True),
    ]
    department.refresh_from_db()
    states = State.objects.filter(project=department.queue_project)
    assert [state.name for state in states] == [status.name_en for status in found], "in the same order"
    assert queues.status(department.id, "open").state.name == "Open"


@pytest.mark.feature("queue")
def test_a_request_has_a_number_and_starts_as_a_draft(department):
    department.refresh_from_db()
    issues = [Issue.objects.create(name="New laptop", project=department.queue_project) for _ in range(2)]
    assert [queues.number(issue) for issue in issues] == ["IT-1", "IT-2"]
    assert issues[0].state == queues.status(department.id, "draft").state


class TestACodeThatAProjectUses:
    def test_is_not_for_a_new_department(self, sara, workspace):
        project_of("IT", workspace)
        give(sara, ["org.departments.manage"], ORG)
        client = Client()
        client.force_login(sara)
        body = {"name": {"en": "Information technology"}, "code": "IT"}
        response = client.post("/api/pz/departments/", body, "application/json")
        assert (response.status_code, response.json()["code"]) == (409, "code_taken")
        assert response.json()["message"] == "The code IT is already in use. Choose a different one."
        assert not Department.objects.exists()
        assert not Status.objects.exists()

    def test_is_free_again_when_the_project_gets_another_one(self, sara, workspace):
        project = project_of("IT", workspace)
        ProjectIdentifier.objects.create(name="IT", project=project, workspace=workspace)
        Project.objects.filter(id=project.id).update(identifier="WEB")
        with changes.change(sara) as ch:
            departments.create(ch, code="IT", name_en="IT")
        assert ProjectIdentifier.objects.get(name="IT").project == Department.objects.get().queue_project

    def test_of_an_older_department_stops_no_other_change(self, sara, older, workspace):
        older("IT")
        older("HR")
        project = project_of("IT", workspace)
        with changes.change(sara) as ch:
            teams.create(ch, name_en="Approvers")
        assert list(Department.objects.filter(queue_project=None).values_list("code", flat=True)) == ["IT"]
        with pytest.raises(CommandError, match="a project uses their code: IT"):
            call_command("pz_queues")
        Project.objects.filter(id=project.id).update(identifier="WEB")
        call_command("pz_queues")
        assert not Department.objects.filter(queue_project=None).exists()

    def test_is_refused_by_the_function_itself(self, sara, older, workspace):
        project_of("IT", workspace)
        with pytest.raises(Conflict), changes.change(sara):
            queues.ensure(older("IT"))


def test_the_command_is_for_departments_from_before(older, workspace, capsys):
    made = [older(code) for code in ("IT", "HR")]
    for _ in range(2):
        call_command("pz_queues")
    assert capsys.readouterr().out == "2 departments have their queue.\n" * 2
    assert Project.objects.filter(created_by=workspace.owner).count() == 2
    assert Status.objects.filter(department__in=made).count() == 20


@pytest.mark.feature("access")
def test_a_queue_is_known_as_one_and_is_no_place_for_a_role(department, workspace):
    department.refresh_from_db()
    queue, web = department.queue_project, project_of("WEB", workspace)
    for known, project_id in ((True, queue.id), (False, web.id), (False, uuid.uuid4())):
        assert queues.is_queue_project(project_id) is known
        assert hooks.call("is_queue_project", project_id, default=None) is known
    for written in ({"project": queue.id}, f'{{"project": "{queue.id}"}}'):
        with pytest.raises(NotFound):
            places.parse(written)
    assert places.parse({"project": web.id}) == {"project": web.id}
