# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.test import Client
from django.utils import timezone

from orgdesk.core import jobs
from orgdesk.core.audit_models import AuditEntry
from orgdesk.org import changes, deactivation, departments
from orgdesk.org.models import Grant
from orgdesk.tests.give import ORG, give
from plane.celery import app
from plane.db.models import Project, ProjectMember, User, WorkspaceMember
from plane.db.models.session import Session
from plane.license.models import Instance, InstanceAdmin

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-02.6")]

PASSWORD = "dabble-Quartz-19-orbit"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace):
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("plane.authentication.rate_limit.authentication_throttle_allows", lambda request: True)
    Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now(), is_setup_done=True
    )


@pytest.fixture
def admin(make_user):
    admin = make_user("huda@example.com", display_name="Huda")
    give(admin, "org_admin", ORG)
    client = Client()
    client.force_login(admin)
    client.user = admin
    return client


@pytest.fixture
def web(workspace, admin):
    return Project.objects.create(name="Website", identifier="WEB", network=0, workspace=workspace)


@pytest.fixture
def omar(make_user, web):
    """Works in a project and has the app open."""
    omar = make_user("omar@example.com", display_name="Omar")
    omar.set_password(PASSWORD)
    omar.save()
    give(omar, "member", {"project": web.id})
    return omar


def ask(client, user, do="deactivate", **body):
    return client.post(f"/api/od/people/{user.id}/{do}/", json.dumps(body), content_type="application/json")


def refusal(response):
    return response.status_code, response.json()["code"]


def is_member(user):
    return [
        model.objects.filter(member=user, is_active=True).exists() for model in (WorkspaceMember, ProjectMember)
    ] == [True, True]


def sign_in(user):
    form = {"email": user.email, "password": PASSWORD}
    return Client(headers={"user-agent": "test"}).post("/auth/sign-in/", form)["Location"]


def test_ends_everything_at_once_and_keeps_the_record(admin, omar):
    laptop, phone = Client(), Client()
    for client in (laptop, phone):
        client.force_login(omar)
        assert client.get("/api/users/me/").status_code == 200
    assert is_member(omar)

    assert ask(admin, omar, confirm=True).status_code == 204

    for client in (laptop, phone):
        assert client.get("/api/users/me/").status_code == 401
    assert not Session.objects.filter(user_id=str(omar.id)).exists()
    assert not is_member(omar)
    assert Grant.objects.filter(audience__entries__user=omar).count() == 1
    omar.refresh_from_db()
    assert omar.od_person.deactivated_at and not omar.is_active
    entry = AuditEntry.objects.get(action="person.deactivated")
    assert (entry.actor_id, entry.target_id) == (admin.user.id, str(omar.id))


def test_they_cannot_come_back_on_their_own(admin, omar):
    """Plane opens an inactive account at its next sign-in unless it can see that somebody closed it."""
    assert "error_code" not in sign_in(omar)
    User.objects.filter(id=omar.id).update(last_logout_time=None)
    ask(admin, omar, confirm=True)
    assert "USER_ACCOUNT_DEACTIVATED" in sign_in(omar)
    omar.refresh_from_db()
    assert not omar.is_active


def test_coming_back_restores_what_the_grants_still_say(admin, omar):
    ask(admin, omar, confirm=True)
    assert ask(admin, omar, "reactivate").status_code == 204
    assert is_member(omar)
    assert "error_code" not in sign_in(omar)
    omar.refresh_from_db()
    assert omar.od_person.deactivated_at is None

    ask(admin, omar, confirm=True)
    with changes.change(admin.user) as ch:
        Grant.objects.filter(audience__entries__user=omar).first().delete()
        ch.affected_users.add(omar.id)
    ask(admin, omar, "reactivate")
    assert not ProjectMember.objects.filter(member=omar, is_active=True).exists()


def test_doing_it_twice_is_doing_it_once(admin, omar):
    for do in ("deactivate", "deactivate", "reactivate", "reactivate"):
        assert ask(admin, omar, do, confirm=True).status_code == 204
    assert AuditEntry.objects.filter(action__in=("person.deactivated", "person.reactivated")).count() == 2


def test_looking_first_changes_nothing_and_tells_two_numbers(admin, omar, monkeypatch):
    monkeypatch.setattr(deactivation, "_counters", [])
    assert ask(admin, omar).json() == {"open_requests": 0, "pending_approvals": 0}
    deactivation.register_counter(lambda user_id: {"open_requests": 4, "department": "IT", "titles": ["Secret"]})
    deactivation.register_counter(lambda user_id: {"open_requests": 1, "pending_approvals": 2})
    assert ask(admin, omar, confirm=False).json() == {"open_requests": 5, "pending_approvals": 2}
    assert is_member(omar)
    looked = AuditEntry.objects.filter(action="person.deactivation_previewed", target_id=str(omar.id))
    assert looked.count() == 2


def test_what_follows_runs_as_a_job_each(admin, omar, monkeypatch):
    done = []
    monkeypatch.setattr(deactivation, "_follow_ups", {})

    @deactivation.register_follow_up
    def repair(user_id):
        done.append(user_id)

    ask(admin, omar)
    jobs.run_due()
    assert done == []
    ask(admin, omar, confirm=True)
    jobs.run_due()
    assert done == [str(omar.id)]


def test_the_organization_keeps_an_org_admin(admin, person_who_manages_people):
    assert refusal(ask(person_who_manages_people, admin.user, confirm=True)) == (409, "last_org_admin")
    admin.user.refresh_from_db()
    assert admin.user.is_active
    assert admin.get("/api/users/me/").status_code == 200, "the session is still there"


def test_a_department_keeps_a_manager(admin, omar, make_user):
    with changes.change(admin.user) as ch:
        it = departments.create(ch, code="IT", name_en="IT")
    give(omar, "department_manager", {"department": it.id})
    assert refusal(ask(admin, omar, confirm=True)) == (409, "last_manager")
    give(make_user("lina@example.com"), "department_manager", {"department": it.id})
    assert ask(admin, omar, confirm=True).status_code == 204


def test_nobody_closes_their_own_account(admin, make_user):
    give(make_user("other@example.com"), "org_admin", ORG)
    assert refusal(ask(admin, admin.user, confirm=True)) == (409, "own_account")


def test_someone_can_still_open_the_console(admin, omar, make_user):
    console = {"instance": Instance.objects.get(), "role": 20}
    InstanceAdmin.objects.create(user=omar, **console)
    assert refusal(ask(admin, omar, confirm=True)) == (409, "last_console_account")
    InstanceAdmin.objects.create(user=make_user("ops@example.com"), **console)
    assert ask(admin, omar, confirm=True).status_code == 204


@pytest.fixture
def person_who_manages_people(make_user):
    user = make_user("hr@example.com")
    give(user, ["org.people.manage"], ORG)
    client = Client()
    client.force_login(user)
    return client


def test_only_for_those_who_manage_people(omar, make_user, person_who_manages_people):
    lina = Client()
    lina.force_login(make_user("lina@example.com"))
    for do in ("deactivate", "reactivate"):
        assert ask(lina, omar, do, confirm=True).status_code == 403
        assert ask(person_who_manages_people, omar, do, confirm=True).status_code == 204
    bot = make_user("bot@example.com", is_bot=True)
    assert ask(person_who_manages_people, bot, confirm=True).status_code == 404
