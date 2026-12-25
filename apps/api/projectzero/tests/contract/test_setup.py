# SPDX-License-Identifier: AGPL-3.0-only

"""The first person of a new server."""

import re
from datetime import timedelta
from io import StringIO
from threading import Thread

import pytest
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.utils import timezone
from freezegun import freeze_time

from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.core.setup_models import SetupCode
from projectzero.org import access, setup
from projectzero.org.access import ownership
from projectzero.org.workspace import the_workspace
from projectzero.tests.give import ORG
from plane.db.models import User, Workspace, WorkspaceMember
from plane.license.models import Instance, InstanceAdmin

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("sign_in")]

URL = "/api/pz/setup/"
PASSWORD = "Correct-Horse-7-Battery"
PERSON = {
    "organization": "Cedar Office",
    "first_name": "Noor",
    "last_name": "Saleh",
    "email": "Noor@Example.com",
    "password": PASSWORD,
    "language": "ar",
    "timezone": "Asia/Riyadh",
}
NOT_FOUND = {"code": "not_found", "details": {}}


@pytest.fixture(autouse=True)
def new_server(monkeypatch, db):
    monkeypatch.setattr("plane.authentication.rate_limit.AuthenticationThrottle.allow_request", lambda *args: True)
    return Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now()
    )


def printed(*args):
    out = StringIO()
    call_command("pz_setup_code", *args, stdout=out)
    return out.getvalue()


def new_code():
    return re.search(r"^ +([2-9A-HJ-NP-Z]{4}-[2-9A-HJ-NP-Z]{4}-[2-9A-HJ-NP-Z]{4})$", printed(), re.M)[1]


def send(body, address=URL, client=None):
    response = (client or Client()).post(address, body, content_type="application/json")
    told = response.json() if response.content else {}
    told.pop("message", None)
    return response.status_code, told


def found(code, client=None, **changed):
    return send({**PERSON, "code": code, **changed}, client=client)


def needed():
    response = Client().get(URL)
    assert response.json().keys() == {"needed"}
    assert Client().get("/api/instances/").json()["instance"]["needs_setup"] == response.json()["needed"]
    return response.json()["needed"]


def test_the_code_makes_the_organization_and_its_owner():
    code, client = new_code(), Client()
    assert needed()
    assert SetupCode.objects.get().code_hash != code and code not in str(SetupCode.objects.values())
    # Typed as people type it.
    assert send({"code": f" {code.lower().replace('-', ' ')} "}, URL + "code/") == (204, {})
    assert found(code, client) == (201, {"slug": "cedar-office"})

    workspace, person = the_workspace(), User.objects.get(email="noor@example.com")
    assert (workspace.name, workspace.timezone) == ("Cedar Office", "Asia/Riyadh")
    assert workspace.owner != person and not workspace.owner.is_active
    assert ownership.current_id() == person.id and access.can(person.id, "org.admins.manage", ORG)
    assert WorkspaceMember.objects.filter(workspace=workspace, member=person, is_active=True).exists()
    assert (person.display_name, person.user_timezone, person.check_password(PASSWORD)) == (
        "Noor Saleh",
        "Asia/Riyadh",
        True,
    )
    assert (person.profile.language, person.profile.is_onboarded) == ("ar", True)
    assert (OrgSettings.get().default_locale, OrgSettings.get().timezone) == ("ar", "Asia/Riyadh")
    assert Instance.objects.get().is_setup_done and not InstanceAdmin.objects.exists()
    assert AuditEntry.objects.filter(action="org.founded", actor_id=person.id).count() == 1
    assert client.get("/api/pz/me/").json()["id"] == str(person.id)
    assert client.get("/api/users/me/workspaces/").json()[0]["slug"] == "cedar-office"


def test_a_used_code_opens_nothing():
    code = new_code()
    assert found(code)[0] == 201
    assert not needed()
    for body in ({"code": code}, {"code": "WRONG"}, {}):
        assert send({**PERSON, "email": "second@example.com", **body}) == (404, NOT_FOUND)
        assert send(body, URL + "code/") == (404, NOT_FOUND)
    assert "set up already" in printed()
    assert printed("--at-start") == ""
    assert not SetupCode.objects.exists() and User.objects.filter(is_bot=False).count() == 1


def test_a_new_code_ends_the_one_before():
    first, second = new_code(), new_code()
    assert found(first) == (403, {"code": "setup_code_wrong", "details": {}})
    assert found(second)[0] == 201


def test_wrong_tries_are_counted_for_everybody_and_lock_the_setup():
    code = new_code()
    start = timezone.now()
    with freeze_time(start):
        # From other browsers and addresses, at both addresses of ours, and with or without the rest.
        for number in range(setup.WRONG):
            client = Client(REMOTE_ADDR=f"203.0.113.{number}")
            wrong = [{"code": "ABCD-EFGH-JKLM"}, {**PERSON, "code": ""}][number % 2]
            assert send(wrong, URL + ("code/" if number % 2 else ""), client) == (
                403,
                {"code": "setup_code_wrong", "details": {}},
            )
        assert found(code) == (429, {"code": "setup_locked", "details": {"minutes": 15}})
        assert needed()
    with freeze_time(start + timedelta(minutes=14)):
        assert send({"code": code}, URL + "code/") == (429, {"code": "setup_locked", "details": {"minutes": 1}})
    with freeze_time(start + timedelta(minutes=16)):
        assert found("ABCD-EFGH-JKLM")[0] == 403  # one try is no new lock
        assert found(code)[0] == 201


def test_a_new_code_ends_the_lock():
    new_code()
    for _ in range(setup.WRONG):
        found("WRONG")
    assert found("WRONG")[0] == 429
    assert found(new_code())[0] == 201


def test_only_the_code_shows_what_is_wrong_with_the_rest():
    code = new_code()
    assert send({"code": "WRONG", "email": "no address"})[1]["code"] == "setup_code_wrong"
    status, told = found(code, email="no address", password="password", language="xx", organization="")
    assert (status, told["code"]) == (422, "invalid")
    assert told["details"]["fields"].keys() == {"email", "password", "language", "organization"}
    assert told["details"]["fields"]["password"] == ["weak"]
    assert SetupCode.objects.get().wrong == 1  # the right code is no wrong try
    assert send([1, 2])[0] == 422
    setup.account("taken@example.com", is_bot=True)
    assert found(code, email="taken@example.com") == (
        409,
        {"code": "has_account", "details": {"email": "taken@example.com"}},
    )
    assert not Workspace.objects.exists() and found(code)[0] == 201


@pytest.mark.parametrize(
    ("name", "slug"),
    [("شركة الأرز", "organization"), ("Admin", "organization"), ("Ärzte & Söhne GmbH", "arzte-sohne-gmbh")],
)
def test_any_name_gives_an_address(name, slug):
    assert found(new_code(), organization=name) == (201, {"slug": slug})
    assert the_workspace().name == name


def test_a_workspace_without_people_keeps_its_address():
    call_command("pz_bootstrap", name="Draft", slug="draft")
    assert found(new_code()) == (201, {"slug": "draft"})
    assert the_workspace().name == "Cedar Office"


def test_the_account_of_the_console_does_not_end_the_setup():
    call_command("pz_emergency_account", email="emergency@example.com", stdout=StringIO())
    assert needed() and found(new_code())[0] == 201


@pytest.mark.parametrize("has_owner", [True, False])
def test_an_organization_with_people_is_never_founded_again(make_user, has_owner):
    """Without an Owner, as after an old upgrade, `pz_transfer_owner` is the way."""
    code = new_code()
    if has_owner:
        call_command("pz_bootstrap", name="Old", slug="old", org_admin="huda@example.com")
        assert Instance.objects.get().is_setup_done
    else:
        make_user("huda@example.com")
    assert not needed()
    assert found(code) == (404, NOT_FOUND)
    assert "set up already" in printed()


def test_the_first_sign_up_of_the_console_and_of_the_app_are_closed():
    form = {"email": "eve@example.com", "password": PASSWORD, "first_name": "Eve", "company_name": "Eve"}
    for done in (False, True):
        Instance.objects.update(is_setup_done=done)
        assert Client().post("/api/instances/admins/sign-up/", form).status_code == 404
        assert "error_code" in Client().post("/auth/sign-up/", form)["Location"]
        for address in ("/auth/magic-sign-up/", "/auth/spaces/sign-up/", "/api/instances/workspaces/"):
            assert Client().post(address, form).status_code == 404
    assert not User.objects.exists() and needed()


@pytest.mark.django_db(transaction=True)
class TestAtOnce:
    """Several people press at the same moment, each in a connection of their own."""

    def run(self, *presses):
        outcome = [None] * len(presses)

        def press(number, act):
            try:
                outcome[number] = act()
            finally:
                connection.close()

        threads = [Thread(target=press, args=each) for each in enumerate(presses)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        return outcome

    def test_one_of_them_becomes_the_owner(self):
        code = new_code()
        outcome = self.run(*(lambda n=n: found(code, email=f"person{n}@example.com") for n in range(4)))
        assert sorted(status for status, _ in outcome) == [201, 404, 404, 404]
        assert Workspace.objects.count() == 1 and User.objects.filter(is_bot=False).count() == 1
        assert User.objects.get(is_bot=False).id == ownership.current_id()

    def test_no_wrong_try_is_lost(self):
        new_code()
        outcome = self.run(*(lambda: found("WRONG") for _ in range(setup.WRONG + 2)))
        assert sorted(status for status, _ in outcome) == [403] * setup.WRONG + [429] * 2
