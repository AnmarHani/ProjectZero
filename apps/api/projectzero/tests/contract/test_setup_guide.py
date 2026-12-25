# SPDX-License-Identifier: AGPL-3.0-only

"""The guide that leads an Owner and admins through a new organization."""

import json

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.ins.dashboard_models import Dashboard
from projectzero.org import setup
from projectzero.org.models import Department, Totp
from projectzero.org.workspace import the_workspace
from projectzero.req import portal, ready_made, types
from projectzero.req.models import Request, RequestType
from projectzero.req.queues import number
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, IssueActivity, Project, User
from plane.license.models import Instance, InstanceAdmin

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("sign_in")]

ALL = ["look", "language", "people", "departments", "teams", "sign_in", "email", "ai", "example", "way_back"]


@pytest.fixture(autouse=True)
def without_email(monkeypatch):
    """The settings of the test container name a mail server."""
    monkeypatch.delenv("EMAIL_HOST", raising=False)


@pytest.fixture
def owner(db):
    """The person who has just founded the organization."""
    Instance.objects.create(instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now())
    person, _ = setup.found(
        setup.new_code(),
        organization="Cedar Office",
        first_name="Noor",
        last_name="",
        email="noor@example.com",
        password="x",
        language="en",
        timezone="Asia/Riyadh",
    )
    return person


@pytest.fixture
def admin(owner, make_user):
    sara = make_user("sara@example.com", display_name="Sara")
    give(sara, "admin", ORG)
    return sara


def call(user, method, address, body=None):
    client = Client()
    client.force_login(user)
    response = client.generic(
        method, f"/api/pz/setup/{address}", "" if body is None else json.dumps(body, default=str), "application/json"
    )
    return response.status_code, response.json() if response.content else None


def states(user):
    status, answer = call(user, "GET", "guide/")
    assert status == 200
    return {row["key"]: row["state"] for row in answer["steps"]}


def test_a_new_organization_has_every_step_before_it(owner):
    assert states(owner) == dict.fromkeys(ALL)


def test_everybody_who_runs_the_organization_shares_the_progress(owner, admin):
    call(owner, "PATCH", "guide/", {"step": "look"})
    call(owner, "PATCH", "guide/", {"step": "ai", "state": "skipped"})
    seen = states(admin)
    # Only the Owner makes the way back in, and somebody else is here already.
    assert list(seen) == ALL[:-1]
    assert (seen["look"], seen["ai"], seen["people"]) == ("done", "skipped", "done")
    # What is done stays done when somebody looks at it again and goes on.
    call(admin, "PATCH", "guide/", {"step": "look", "state": "skipped"})
    assert states(owner)["look"] == "done"
    assert call(admin, "PATCH", "guide/", {"step": "way_back"})[0] == 422
    assert call(admin, "PATCH", "guide/", {"step": "nothing"})[0] == 422


def test_the_reminder_on_home_can_be_put_away(owner):
    assert call(owner, "GET", "guide/")[1]["hidden"] is False
    assert call(owner, "PATCH", "guide/", {"hidden": True})[1]["hidden"] is True


def test_what_is_there_already_is_done(owner):
    call(
        owner, "POST", "departments/", {"departments": [{"name": "Archive", "manager": owner.id}], "with_types": False}
    )
    assert states(owner)["departments"] == "done"


@pytest.mark.parametrize(
    "method, address",
    [
        ("GET", "guide/"),
        ("PATCH", "guide/"),
        ("GET", "departments/"),
        ("POST", "departments/"),
        ("GET", "example/"),
        ("POST", "example/"),
        ("DELETE", "example/"),
        ("GET", "way-back/"),
        ("POST", "way-back/"),
    ],
)
def test_nobody_else_gets_near_it(owner, make_user, method, address):
    assert call(make_user("omar@example.com"), method, address, {})[0] == 403


def test_departments_come_with_request_types_that_work(owner, make_user):
    omar = make_user("omar@example.com", display_name="Omar")
    wanted = [{"key": "it", "manager": omar.id}, {"key": "finance", "manager": owner.id}]
    status, answer = call(owner, "POST", "departments/", {"departments": wanted, "with_types": True})
    assert status == 201, answer
    assert {row["code"] for row in answer["results"]} == {"IT", "FIN"}
    made = RequestType.objects.filter(department__code="IT")
    assert made.count() == 3 and all(type.current_version for type in made)
    # Everybody can send one, and the manager resolves it.
    lina = make_user("lina@example.com")
    assert [len(group["types"]) for group in portal.types_for(lina.id)] == [3, 3]
    assert types.resolvers(made[0]) == {omar.id}
    assert {row["key"] for row in call(owner, "GET", "departments/")[1]["results"] if row["is_there"]} == {
        "it",
        "finance",
    }


@pytest.mark.parametrize("key", ready_made.READY)
def test_every_ready_department_can_be_made(owner, key):
    body = {"departments": [{"key": key, "manager": owner.id}], "with_types": True}
    status, answer = call(owner, "POST", "departments/", body)
    assert status == 201, answer
    row = Department.objects.get(code=ready_made.READY[key]["code"])
    assert row.name_en and row.name_ar


def test_departments_of_their_own(owner):
    names = ["Research and development", "الأرشيف", "المستودع", "Lab", "X"]
    body = {"departments": [{"name": name, "manager": owner.id} for name in names], "with_types": True}
    status, answer = call(owner, "POST", "departments/", body)
    assert status == 201, answer
    assert set(Department.objects.values_list("code", "name_en", "name_ar")) == {
        ("RAD", "Research and development", ""),
        ("DD", "", "الأرشيف"),
        ("DD2", "", "المستودع"),
        ("LAB", "Lab", ""),
        ("XD", "X", ""),
    }
    # One that exists stops all of them.
    body["departments"] = [{"name": "New", "manager": str(owner.id)}, {"name": "Lab", "manager": str(owner.id)}]
    status, answer = call(owner, "POST", "departments/", body)
    assert (status, answer["code"], answer["details"]) == (409, "department_exists", {"name": "Lab"})
    assert not Department.objects.filter(name_en="New").exists()


def test_the_example_comes_and_goes_as_a_whole(owner, admin):
    body = {"departments": [{"key": "it", "manager": owner.id}], "with_types": True}
    call(owner, "POST", "departments/", body)
    mine = Project.objects.create(name="Real", identifier="REAL", workspace=the_workspace(), network=0)
    status, answer = call(owner, "POST", "example/")
    made = answer["example"]
    assert status == 201 and all(made.values())
    assert states(owner)["example"] == "done"
    tasks = Issue.objects.filter(project=made["project"])
    assert tasks.count() == 8 and set(tasks.values_list("state__group", flat=True)) >= {"completed", "started"}
    request = Request.objects.visible_to(owner.id).get()
    assert made["request"] == number(request.issue)
    # Nobody else is let in, and nobody else learns more than that it is there.
    assert call(admin, "GET", "example/")[1] == {"example": {"project": None, "request": None, "dashboard": None}}
    assert call(owner, "POST", "example/")[0] == 409

    assert call(admin, "DELETE", "example/")[0] == 204
    assert not Project.all_objects.filter(id=made["project"]).exists()
    assert not Issue.all_objects.filter(id=request.pk).exists()
    assert not Dashboard.objects.filter(id=made["dashboard"]).exists()
    assert Project.objects.filter(id=mine.id).exists()
    assert call(owner, "GET", "example/")[1] == {"example": None} and states(owner)["example"] == "done"
    assert call(admin, "DELETE", "example/")[0] == 204
    # And again, with the same short code.
    assert call(owner, "POST", "example/")[0] == 201


def test_the_example_without_a_department(owner):
    status, answer = call(owner, "POST", "example/")
    assert status == 201 and answer["example"]["request"] is None
    # What the history says about a task that somebody deleted, which belongs to no task any more.
    mine = Project.objects.create(name="Real", identifier="REAL", workspace=the_workspace(), network=0)
    deleted = IssueActivity.objects.create(project=mine, workspace=the_workspace(), comment="deleted the issue")
    assert call(owner, "DELETE", "example/")[0] == 204
    assert IssueActivity.objects.filter(id=deleted.id).exists()


def test_the_way_back_in_is_shown_once(owner):
    assert call(owner, "GET", "way-back/")[1] == {"exists": False}
    assert call(owner, "POST", "way-back/", {"email": "noor@example.com"})[1]["code"] == "has_account"
    status, way = call(owner, "POST", "way-back/", {"email": "Safe@Example.com"})
    assert status == 201 and way["address"].startswith("otpauth://") and len(way["codes"]) == 10
    account = InstanceAdmin.objects.get().user
    assert account.email == "safe@example.com" and account.is_bot and account.check_password(way["password"])
    assert Totp.objects.filter(user=account).exists()
    entry = AuditEntry.objects.get(action="emergency_signin.factor_set")
    assert entry.actor_id == owner.id
    assert way["password"] not in str(list(AuditEntry.objects.values()))
    assert call(owner, "GET", "way-back/")[1] == {"exists": True}
    assert call(owner, "POST", "way-back/", {"email": "other@example.com"})[1]["code"] == "account_exists"
    assert User.objects.filter(is_bot=True, is_active=True).count() == 1
    assert OrgSettings.get().setup == {}
