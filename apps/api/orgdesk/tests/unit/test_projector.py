# SPDX-License-Identifier: AGPL-3.0-only

from threading import Event, Thread

import pytest
from django.core.management import call_command
from django.db import connection, transaction
from django.test import Client
from django.utils import timezone

from orgdesk.core import notify
from orgdesk.core.permissions import BUILTIN_ROLES
from orgdesk.org import access, audience, changes, departments, grants, groups, people, projector, roles
from orgdesk.org.models import Department, Grant
from orgdesk.org.projector_tasks import reconcile
from orgdesk.tests.give import EVERYONE, ORG, give, take
from plane.db.models import (
    Estimate,
    Label,
    Notification,
    Project,
    ProjectMember,
    ProjectUserProperty,
    WorkspaceMember,
)

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-03.6")]

LEVEL = {key: role.tier for key, role in BUILTIN_ROLES.items()}


@pytest.fixture
def admin(workspace):
    give(workspace.owner, "org_admin", ORG)
    return workspace.owner


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com")


@pytest.fixture
def project(workspace):
    """`project("WEB")`: a project that nobody is in."""

    def make(name):
        return Project.objects.create(name=name, identifier=name, workspace=workspace, network=0)

    return make


@pytest.fixture
def web(project):
    return project("WEB")


@pytest.fixture
def change(admin):
    return lambda: changes.change(admin)


def grant(ch, who, role, place):
    entries = who if isinstance(who, list) else [{"kind": "person", "id": who.id}]
    return grants.grant(ch, roles.builtin(role), audience.make(entries), {"project": place.id})


def memberships(user, place=None):
    """[(level, active)] of every row, with those that are marked as deleted."""
    rows = ProjectMember.all_objects.filter(member=user, **({"project": place} if place else {}))
    return sorted(rows.values_list("role", "is_active"))


def in_workspace(user):
    return list(WorkspaceMember.all_objects.filter(member=user).values_list("role", "is_active"))


class TestOneRowForEachPersonAndProject:
    def test_follows_the_grants(self, change, sara, web):
        with change() as ch:
            viewer = grant(ch, sara, "viewer", web)
        assert memberships(sara) == [(5, True)]
        row = ProjectMember.objects.get(member=sara)
        assert (row.project, row.workspace) == (web, web.workspace)

        with change() as ch:
            manager = grant(ch, sara, "project_manager", web)
        assert memberships(sara) == [(20, True)]
        with change() as ch:
            grants.revoke(ch, manager)
        assert memberships(sara) == [(5, True)]

        with change() as ch:
            grants.revoke(ch, viewer)
        assert memberships(sara) == [(5, False)]
        with change() as ch:
            grant(ch, sara, "member", web)
        assert memberships(sara) == [(15, True)]
        assert ProjectMember.all_objects.get(member=sara).id == row.id

    def test_is_written_in_the_transaction_of_the_change(self, change, sara, web):
        with pytest.raises(ZeroDivisionError), change() as ch:
            grant(ch, sara, "member", web)
            projector.project([sara.id])
            assert memberships(sara) == [(15, True)]
            raise ZeroDivisionError
        assert memberships(sara) == []

    def test_for_every_member_of_a_group_and_of_a_department(self, change, sara, omar, web, project):
        app = project("APP")
        with change() as ch:
            group = groups.create(ch, name_en="Design")
            department = departments.create(ch, code="IT", name_en="IT")
            grant(ch, [{"kind": "group", "id": group.id}], "member", web)
            grant(ch, [{"kind": "department", "id": department.id}], "viewer", app)
        with change() as ch:
            for user in (sara, omar):
                groups.add_member(ch, group, user)
                departments.add_member(ch, department, user)
        for user in (sara, omar):
            assert (memberships(user, web), memberships(user, app)) == ([(15, True)], [(5, True)])
        with change() as ch:
            groups.remove_member(ch, group, sara)
            departments.remove_member(ch, department, omar)
        assert (memberships(sara, web), memberships(sara, app)) == ([(15, False)], [(5, True)])
        assert (memberships(omar, web), memberships(omar, app)) == ([(15, True)], [(5, False)])

    def test_follows_a_role_that_changes(self, change, sara, web):
        with change() as ch:
            helper = roles.create_role(ch, place_type="project", tier=5, name_en="Helper")
            grants.give(ch, helper, audience.make([{"kind": "person", "id": sara.id}]), {"project": web.id})
        assert memberships(sara) == [(5, True)]
        with change() as ch:
            roles.update_role(ch, helper, tier=15)
        assert memberships(sara) == [(15, True)]

    def test_is_there_when_the_person_had_display_settings_before(self, sara, web, project):
        ProjectUserProperty.objects.create(project=web, user=sara, sort_order=500)
        give(sara, "member", {"project": web.id})
        give(sara, "member", {"project": project("APP").id})
        assert memberships(sara) == [(15, True)] * 2
        orders = ProjectUserProperty.objects.filter(user=sara).order_by("project__name")
        assert list(orders.values_list("project__name", "sort_order")) == [("APP", -9500), ("WEB", 500)]

    @pytest.mark.fr("FR-04.13")
    def test_is_never_made_for_the_queue_of_a_department(self, sara, web):
        ProjectMember.objects.create(project=web, member=sara, role=15)
        with changes.automatic():
            Department.objects.create(code="IT", name_en="IT", queue_project=web)
        give([EVERYONE], "project_manager", {"project": web.id})
        assert memberships(sara) == [(15, False)]
        assert not ProjectMember.objects.filter(is_active=True).exists()


class TestWorkspace:
    @pytest.mark.fr("FR-04.7")
    def test_everyone_who_works_here_is_a_member_and_nobody_more(self, workspace, admin, sara, omar):
        WorkspaceMember.objects.create(workspace=workspace, member=omar, role=5)
        reconcile()
        assert [in_workspace(user) for user in (admin, sara, omar)] == [[(15, True)]] * 3

    def test_someone_who_leaves_is_in_nothing_until_they_come_back(self, sara, web):
        give([EVERYONE], "member", {"project": web.id})
        for is_active in (False, True):
            sara.is_active = is_active
            sara.save()
            projector.project([sara.id])
            assert (in_workspace(sara), memberships(sara)) == ([(15, is_active)], [(15, is_active)])

    def test_rows_of_bots_are_left_alone(self, make_user, workspace, web):
        """Plane's starter content is made by one, and its row gives the web app the name of the author."""
        bot, idle = (make_user(f"{name}@example.com", is_bot=True) for name in ("bot", "idle"))
        WorkspaceMember.objects.create(workspace=workspace, member=bot, role=15)
        ProjectMember.objects.create(project=web, member=bot, role=20)
        give([EVERYONE], "member", {"project": web.id})
        projector.project([bot.id, idle.id])
        reconcile()
        assert (in_workspace(bot), memberships(bot)) == ([(15, True)], [(20, True)])
        assert (in_workspace(idle), memberships(idle)) == ([], [])

    def test_nothing_happens_before_there_is_one(self, sara):
        projector.project([sara.id])
        reconcile()
        assert in_workspace(sara) == []
        call_command("od_bootstrap", name="Northwind", slug="northwind", org_admin=sara.email)
        assert in_workspace(sara) == [(15, True)]


class TestReconcile:
    def test_switches_off_what_no_grant_explains(self, sara, omar, web, make_user):
        bot = make_user("bot@example.com", is_bot=True)
        ProjectMember.objects.create(project=web, member=sara, role=20)
        for user in (omar, bot):  # as Plane deletes them
            ProjectMember.objects.create(project=web, member=user, role=15, deleted_at=timezone.now())
            WorkspaceMember.objects.create(workspace=web.workspace, member=user, role=15, deleted_at=timezone.now())
        reconcile()
        assert memberships(sara) == [(20, False)]
        assert memberships(omar) == memberships(bot) == [(15, False)]
        assert in_workspace(bot) == [(15, False)]
        # Omar works here, so the same row counts again.
        assert WorkspaceMember.objects.get(member=omar).is_active and in_workspace(omar) == [(15, True)]

    def test_writes_what_the_grants_say(self, sara, omar, web):
        for user in (sara, omar):
            give(user, "member", {"project": web.id})
        ProjectMember.objects.filter(member=sara).update(role=20)
        ProjectMember.objects.filter(member=omar).update(deleted_at=timezone.now(), is_active=False)
        row = ProjectMember.all_objects.get(member=omar)
        reconcile()
        assert memberships(sara) == memberships(omar) == [(15, True)]
        assert ProjectMember.objects.get(member=omar).id == row.id

    def test_keeps_one_of_two_rows(self, sara, web):
        give(sara, "member", {"project": web.id})
        kept = ProjectMember.objects.get(member=sara)
        copy = ProjectMember(project=web, workspace=web.workspace, member=sara, role=20, deleted_at=timezone.now())
        ProjectMember.objects.bulk_create([copy])
        reconcile()
        assert memberships(sara) == [(15, True), (20, False)]
        assert ProjectMember.objects.get(member=sara) == kept

    def test_ends_access_to_a_deleted_project(self, sara, web):
        give(sara, "member", {"project": web.id})
        Project.objects.filter(id=web.id).update(deleted_at=timezone.now())
        reconcile()
        assert memberships(sara) == [(15, False)]

    def test_writes_nothing_when_all_is_well(self, sara, omar, web, django_capture_on_commit_callbacks):
        give([EVERYONE], "member", {"project": web.id})
        take(give(omar, "project_manager", {"project": web.id}))

        def rows():
            return [list(model.all_objects.order_by("id").values()) for model in (WorkspaceMember, ProjectMember)]

        before = rows()
        with django_capture_on_commit_callbacks() as later:
            reconcile()
        assert (rows(), later) == (before, [])

    @pytest.mark.django_db(transaction=True)
    def test_waits_for_a_change_so_that_it_gives_nothing_back(self, change, sara, web):
        """It must not read the grants before a revocation and write the rows after it."""
        given = give(sara, "member", {"project": web.id})
        started = Event()

        def repair():
            started.set()
            try:
                reconcile()
            finally:
                connection.close()

        thread = Thread(target=repair)
        with change() as ch:
            thread.start()
            started.wait(5)
            thread.join(0.5)
            assert thread.is_alive(), "it did not wait"
            grants.revoke(ch, given)
        thread.join(10)
        assert memberships(sara) == [(15, False)]


class TestWhatAPersonKeeps:
    """Nothing of a project that they lost."""

    @pytest.fixture
    def lists(self, workspace):
        def read(user):
            client = Client()
            client.force_login(user)
            found = [client.get(f"/api/workspaces/{workspace.slug}/{name}/") for name in ("labels", "estimates")]
            assert [response.status_code for response in found] == [200, 200]
            return [[row["name"] for row in response.json()] for response in found]

        return read

    @pytest.mark.fr("FR-04.13")
    def test_no_list_that_plane_remembers(self, sara, omar, web, lists, django_capture_on_commit_callbacks):
        Label.objects.create(name="urgent", project=web, workspace=web.workspace)
        web.estimate = Estimate.objects.create(name="points", project=web)
        web.save()
        with django_capture_on_commit_callbacks(execute=True):
            kept = give(omar, "member", {"project": web.id})
            projector.project([sara.id])
        assert (lists(sara), lists(omar)) == ([[], []], [["urgent"], ["points"]])
        with django_capture_on_commit_callbacks(execute=True):
            given = give(sara, "member", {"project": web.id})
        assert lists(sara) == [["urgent"], ["points"]]
        Label.objects.filter(project=web).update(name="late")
        assert lists(sara)[0] == ["urgent"], "Plane no longer remembers this list, so nothing needs to clear it"

        with django_capture_on_commit_callbacks(execute=True):
            take(given)
            with pytest.raises(ZeroDivisionError), transaction.atomic():
                take(kept)
                raise ZeroDivisionError
        assert lists(sara) == [[], []]
        assert lists(omar) == [["urgent"], ["points"]]

    def test_no_notice(self, sara, omar, web, project, monkeypatch):
        app = project("APP")
        given = [give(user, "member", {"project": web.id}) for user in (sara, omar)]
        give(sara, "member", {"project": app.id})

        def notices():
            rows = Notification.objects.order_by("receiver__email", "project__name")
            return list(rows.values_list("receiver__email", "project__name"))

        for user, about in ((sara, web), (sara, app), (omar, web)):
            Notification.objects.create(
                workspace=web.workspace,
                project=about,
                receiver=user,
                title="x",
                sender="in_app:issue_activities:assigned",
                entity_name="issue",
            )
        take(give(sara, "project_manager", {"project": web.id}))  # still a member
        assert len(notices()) == 3
        take(given[0])
        assert notices() == [("omar@example.com", "WEB"), ("sara@example.com", "APP")]

        forgotten = []
        monkeypatch.setattr(notify, "forget", lambda user_id, place: forgotten.append((user_id, place)))
        reconcile()
        assert forgotten == []
        ProjectMember.objects.filter(member=sara, project=web).update(is_active=True)
        reconcile()
        assert forgotten == [(sara.id, {"project": web.id})]


def test_the_level_is_the_one_that_access_names(make_user, web, project):
    """Every combination of a person's own role and one that they have with everyone."""
    app = project("APP")
    for role in ("viewer", "member", "project_manager"):
        give(make_user(f"{role}@example.com"), role, {"project": web.id})
    give([EVERYONE], "member", {"project": web.id})
    give([EVERYONE], "viewer", {"project": app.id})
    reconcile()
    for user in people.active():
        for place in (web, app):
            assert memberships(user, place) == [(access.tier(user.id, place.id), True)]
    assert memberships(make_user("new@example.com")) == []
    assert Grant.objects.count() == 5
