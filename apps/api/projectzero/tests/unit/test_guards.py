# SPDX-License-Identifier: AGPL-3.0-only

from importlib import import_module
from uuid import uuid4

import pytest
from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from projectzero.org import access, changes, departments, projector, roles
from projectzero.org.models import Grant, Role
from projectzero.req.models import Decision
from projectzero.tests.give import give
from plane.db.models import (
    APIToken,
    DeployBoard,
    Issue,
    IssueRelation,
    Project,
    ProjectMember,
    Webhook,
    WorkspaceMember,
)

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("access")]

migration = import_module("projectzero.org.migrations.0001_guards_g2_g4")
g1 = import_module("projectzero.org.migrations.0005_projector_g1")
queue_guards = import_module("projectzero.req.migrations.0001_queue_g3_g6")


def run(step, apps=apps):
    with connection.schema_editor() as editor:
        step(apps, editor)


def as_they_are():
    """The models as a migration gets them, for the tables of today."""
    return MigrationExecutor(connection).loader.project_state().apps


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


def test_a_project_cannot_be_made_public(project):
    with pytest.raises(IntegrityError, match="pz_g2_secret"), transaction.atomic():
        Project.objects.filter(pk=project.pk).update(network=2)


def test_a_project_cannot_be_published(project):
    with pytest.raises(IntegrityError, match="Guard G4"), transaction.atomic():
        DeployBoard.objects.create(entity_name="project", entity_identifier=project.id, project=project)


def test_an_existing_database_is_made_to_fit_and_then_guarded(workspace):
    run(migration.remove_guards)
    for deleted_at in (None, "2026-01-01T00:00:00Z"):
        name = f"p-{deleted_at}"
        project = Project.objects.create(
            name=name, identifier=name[:12], workspace=workspace, network=2, deleted_at=deleted_at
        )
        DeployBoard.objects.create(entity_name="project", entity_identifier=project.id, project=project)
    Webhook.objects.create(workspace=workspace, url="https://hook.example.com")
    APIToken.objects.create(user=workspace.owner, workspace=workspace)

    run(migration.make_data_fit)
    run(migration.add_guards)

    projects = Project._base_manager.values_list("network", "guest_view_all_features")
    assert list(projects) == [(0, True), (0, True)]
    assert not DeployBoard._base_manager.exists()
    assert [Webhook.objects.get().is_active, APIToken.objects.get().is_active] == [False, False]
    test_a_project_cannot_be_made_public(Project.objects.get())


def test_the_guards_can_be_removed(project):
    run(migration.remove_guards)
    Project.objects.filter(pk=project.pk).update(network=2)
    DeployBoard.objects.create(entity_name="project", entity_identifier=project.id, project=project)


@pytest.mark.feature("access")
class TestG1:
    @pytest.fixture(autouse=True)
    def today(self, monkeypatch):
        """The roles of that time have other names today (pz_req.0007_one_rule)."""
        monkeypatch.setattr(g1, "ROLES", {20: "manager", 15: "editor", 5: "reader"})

    def test_nobody_can_be_an_admin_of_the_workspace(self, workspace, make_user):
        row = WorkspaceMember.objects.create(workspace=workspace, member=make_user("sara@example.com"), role=15)
        with pytest.raises(IntegrityError, match="pz_g1_no_admin"), transaction.atomic():
            WorkspaceMember.objects.filter(pk=row.pk).update(role=20)
        with pytest.raises(IntegrityError, match="pz_g1_no_admin"), transaction.atomic():
            WorkspaceMember.objects.create(workspace=workspace, member=workspace.owner, role=20)

    def test_people_keep_their_projects_when_it_comes(self, workspace, project, make_user):
        """Run twice, as after going back."""
        run(g1.remove_guard)
        levels = {"admin": 20, "sara": 15, "omar": 5}
        people = {name: make_user(f"{name}@example.com") for name in (*levels, "gone", "outside")}
        bot = make_user("bot@example.com", is_bot=True)
        for name, user in people.items():
            WorkspaceMember.objects.create(workspace=workspace, member=user, role=20 if name == "admin" else 15)
        WorkspaceMember.objects.create(workspace=workspace, member=bot, role=20)
        WorkspaceMember.objects.create(
            workspace=workspace, member=workspace.owner, role=20, deleted_at=timezone.now(), is_active=False
        )
        for name, level in levels.items():
            ProjectMember.objects.create(project=project, member=people[name], role=level)
        ProjectMember.objects.create(project=project, member=people["gone"], role=20, is_active=False)
        ProjectMember.objects.create(project=project, member=people["outside"], role=20, deleted_at=timezone.now())
        ProjectMember.objects.create(project=project, member=bot, role=20)

        tables = as_they_are()
        for _ in range(2):
            run(g1.give_members_their_role, tables)
            run(g1.make_admins_members, tables)
            run(g1.add_guard)
            run(g1.remove_guard)
        run(g1.add_guard)
        projector.reconcile()

        assert Grant.objects.count() == 3
        assert {name: access.tier(user.id, project.id) for name, user in people.items()} == {
            **levels,
            "gone": 0,
            "outside": 0,
        }
        rows = ProjectMember.all_objects.filter(is_active=True, member__is_bot=False)
        assert dict(rows.values_list("member__email", "role")) == {
            f"{name}@example.com": level for name, level in levels.items()
        }
        assert set(WorkspaceMember.all_objects.values_list("role", flat=True)) == {15}
        assert access.held(people["admin"].id).keys() == {("project", project.id)}

    def test_the_roles_may_not_be_there_yet(self, workspace, project, make_user):
        """A database that gets every migration at once has them only at the end."""
        Role.objects.all()._raw_delete("default")
        sara = make_user("sara@example.com")
        ProjectMember.objects.create(project=project, member=sara, role=15)
        tables = as_they_are()
        run(g1.give_members_their_role, tables)
        roles.seed()
        assert access.can(sara.id, "project.items.write", {"project": project.id})
        assert Role.objects.get(key="editor").name_en == "Editor"
        give(sara, "manager", {"project": project.id})
        assert Grant.objects.count() == 2


@pytest.fixture
def queue(workspace):
    with changes.change(workspace.owner) as ch:
        department = departments.create(ch, code="IT", name_en="IT")
    department.refresh_from_db()
    return department.queue_project


@pytest.mark.feature("access")
class TestG3:
    def test_nobody_is_a_member_of_a_queue(self, queue, project, make_user):
        sara = make_user("sara@example.com")
        with pytest.raises(IntegrityError, match="Guard G3"), transaction.atomic():
            ProjectMember.objects.create(project=queue, member=sara, role=5, is_active=False)
        row = ProjectMember.objects.create(project=project, member=sara, role=20)
        with pytest.raises(IntegrityError, match="Guard G3"), transaction.atomic():
            ProjectMember.objects.filter(id=row.id).update(project=queue)
        ProjectMember.objects.filter(id=row.id).update(role=15)

    def test_a_grant_that_names_a_queue_gives_nothing(self, queue, make_user):
        sara = make_user("sara@example.com")
        give(sara, "manager", {"project": queue.id})
        projector.reconcile()
        assert WorkspaceMember.objects.filter(member=sara).exists()
        assert not ProjectMember.all_objects.exists()

    def test_a_queue_stays(self, queue, project):
        for column in ("deleted_at", "archived_at"):
            with pytest.raises(IntegrityError, match="Guard G3"), transaction.atomic():
                Project.objects.filter(id=queue.id).update(**{column: timezone.now()})
            Project.objects.filter(id=project.id).update(**{column: timezone.now()})
        with pytest.raises(IntegrityError, match="Guard G3"), transaction.atomic():
            queue.delete()
        with pytest.raises(IntegrityError, match="Guard G3"), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("DELETE FROM projects WHERE id = %s", [queue.id])
        Project.objects.filter(id=queue.id).update(description="Can change")
        Project.all_objects.filter(id=project.id).delete()
        assert Project.all_objects.get().description == "Can change"


@pytest.mark.feature("access")
def test_g6_a_request_has_no_relations(queue, project):
    request, *tasks = (Issue.objects.create(name="Item", project=place) for place in (queue, project, project))
    for ends in ({"issue": request, "related_issue": tasks[0]}, {"issue": tasks[0], "related_issue": request}):
        with pytest.raises(IntegrityError, match="Guard G6"), transaction.atomic():
            IssueRelation.objects.create(project=project, relation_type="blocked_by", **ends)
        with pytest.raises(IntegrityError, match="Guard G6"), transaction.atomic():
            # As Plane's view does it.
            row = IssueRelation(project=project, workspace=project.workspace, relation_type="blocked_by", **ends)
            IssueRelation.objects.bulk_create([row], ignore_conflicts=True)
    relation = IssueRelation.objects.create(issue=tasks[0], related_issue=tasks[1], project=project)
    with pytest.raises(IntegrityError, match="Guard G6"), transaction.atomic():
        IssueRelation.objects.filter(id=relation.id).update(related_issue=request)


@pytest.mark.feature("approvals")
def test_g5_a_decision_stays_as_it_was_made(db):
    decision = Decision(
        request_id=uuid4(), step_id=uuid4(), assignment_id=uuid4(), decided_by=uuid4(), decision="approve"
    )
    decision.save(force_insert=True)
    row = Decision.objects.system("test").filter(pk=decision.pk)
    for write in (lambda: row.update(decision="reject"), row.delete, decision.save, decision.delete):
        with pytest.raises(IntegrityError, match="Guard G5"), transaction.atomic():
            write()
    assert row.get().decision == "approve"
    for values, rule in {
        ("assignment_id", decision.assignment_id): "assignment_id",
        ("decision", "reject"): "pz_req_decision_says_why",
        ("decision", "send_back"): "pz_req_decision_says_why",
    }.items():
        fields = {name: uuid4() for name in ("request_id", "step_id", "assignment_id", "decided_by")}
        with pytest.raises(IntegrityError, match=rule), transaction.atomic():
            Decision(**{**fields, "decision": "approve", **dict([values])}).save(force_insert=True)


def test_g3_and_g6_can_be_removed(queue, project, make_user):
    run(queue_guards.remove_guards)
    ProjectMember.objects.create(project=queue, member=make_user("sara@example.com"), role=20)
    items = [Issue.objects.create(name="Item", project=place) for place in (queue, project)]
    IssueRelation.objects.create(issue=items[0], related_issue=items[1], project=project)
    Project.objects.filter(id=queue.id).update(deleted_at=timezone.now())
