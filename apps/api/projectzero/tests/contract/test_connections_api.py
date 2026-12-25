# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""Connections: who may see and use which, that a secret is never told, and signing in at Google and Microsoft."""

import base64
import hashlib
import json
import logging
from datetime import timedelta
from urllib.parse import parse_qs, parse_qsl, urlsplit
from uuid import uuid4

import pytest
from django.core.cache import cache
from django.utils import timezone
from freezegun import freeze_time

from projectzero.auto.flow import connections, oauth, texts
from projectzero.auto.flow_models import Connection
from projectzero.core import logs, secrets
from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.org import changes, departments
from projectzero.tests.desk import caller, refusal
from projectzero.tests.flows import draft, flow, node
from projectzero.tests.give import ORG, give
from projectzero.tests.net import net  # noqa: F401
from projectzero.tests.office import office  # noqa: F401
from plane.license.models import InstanceConfiguration

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

ROOT, APPS = "automation/connections/", "settings/automation/apps/"
MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
WORD = "MARKER+secret/1"
HOOK, TEAMS_HOOK = "https://hooks.slack.com/services/T0/B0/MARKERslack", "https://a.webhook.office.com/MARKERteams"
SHOP = {"kind": "bearer", "name": "Shop", "hosts": ["api.example.com"], "secret": WORD}
BACK = "http://localhost:3000/api/pz/automation/connections/callback/"


@pytest.fixture
def sara(office):
    give(office.sara, MANAGE, {"project": office.web.id})
    return office.sara


@pytest.fixture
def lina(office):
    give(office.lina, MANAGE, {"project": office.web.id})
    return office.lina


@pytest.fixture
def boss(make_user):
    boss = make_user("boss@office.example.com", display_name="Boss")
    give(boss, ["org.settings.manage"], ORG)
    return boss


def add(user, **given):
    response = caller(user)("POST", ROOT, SHOP | given)
    assert response.status_code == 201, response.content
    return response.json()


def listed(user):
    return [row["name"] for row in caller(user)("GET", ROOT).json()["results"]]


# Adding and changing.


def test_from_adding_to_deleting(office, sara):
    call = caller(sara)
    made = add(sara, name=" Shop ", hosts=["API.example.com", "https://api.example.com/v1", "b.example.com:8443"])
    updated_at = made.pop("updated_at")
    assert updated_at and made == {
        "id": made["id"],
        "kind": "bearer",
        "source": "http",
        "name": "Shop",
        "place": {"person": True},
        "hosts": ["api.example.com", "b.example.com:8443"],
        "account": "",
        "secret_set": True,
        "state": "ok",
        "problem": None,
        "checked_at": None,
    }
    row = Connection.objects.get()
    assert WORD not in row.secret and connections.secret_of(row).headers == {"authorization": f"Bearer {WORD}"}
    path = f"{ROOT}{made['id']}/"
    changed = call("PATCH", path, {"name": "Other", "updated_at": updated_at})
    assert changed.status_code == 200 and (changed.json()["name"], changed.json()["secret_set"]) == ("Other", True)
    refused = call("PATCH", path, {"name": "Late", "updated_at": updated_at})
    assert refusal(refused) == (409, "changed_meanwhile") and "connection" in refused.json()["message"]
    assert call("PATCH", path, {"name": "Late"}).status_code == 422
    assert call("DELETE", path).status_code == 204 and listed(sara) == []
    logged = AuditEntry.objects.filter(target_id=made["id"]).order_by("at", "id")
    assert [entry.action for entry in logged] == ["connection.created", "connection.changed", "connection.deleted"]
    hosts = {"kind": "bearer", "hosts": made["hosts"]}
    assert logged[0].after == {"name": "Shop", **hosts, "keys": ["secret"]}
    assert logged[1].after == {"name": "Other", **hosts} and logged[2].after is None
    assert "MARKER" not in str([(entry.before, entry.after) for entry in logged])


@pytest.mark.parametrize(
    "change, secret_set",
    [
        ({"name": "New"}, True),
        ({"hosts": ["https://api.example.com"]}, True),
        ({"hosts": ["api.example.com", "evil.example.com"]}, False),
        ({"hosts": ["evil.example.com"]}, False),
        ({"kind": "header", "account": "X-Key"}, False),
        ({"kind": "google"}, False),
        ({"hosts": ["evil.example.com"], "secret": "new one"}, True),
    ],
)
def test_a_secret_stays_with_what_it_was_given_for(office, sara, change, secret_set):
    made = add(sara)
    if change.get("kind") == "header":
        change = {**change, "hosts": ["api.example.com"]}
    response = caller(sara)("PATCH", f"{ROOT}{made['id']}/", {**change, "updated_at": made["updated_at"]})
    assert response.status_code == 200, response.content
    shown = response.json()
    without = "needs_sign_in" if shown["kind"] == "google" else "needs_secret"
    assert (shown["secret_set"], shown["state"]) == (secret_set, "ok" if secret_set else without)
    assert bool(Connection.objects.get().secret) == secret_set


@pytest.mark.parametrize(
    "given, code, path",
    [
        ({"kind": "ftp"}, "bad_value", "kind"),
        ({"kind": None}, "bad_value", "kind"),
        ({"kind": ["bearer"]}, "bad_value", "kind"),
        ({"name": ""}, "required", "name"),
        ({"name": "a" * 101}, "bad_text", "name"),
        ({"hosts": []}, "required", "hosts"),
        ({"hosts": "api.example.com"}, "bad_value", "hosts"),
        ({"hosts": ["*.example.com"]}, "bad_host", "hosts"),
        ({"hosts": ["https://me:word@api.example.com"]}, "bad_host", "hosts"),
        ({"hosts": [f"a{n}.example.com" for n in range(11)]}, "too_many", "hosts"),
        ({"secret": "a\r\nX-Other: b"}, "bad_text", "secret"),
        ({"secret": ["a"]}, "bad_text", "secret"),
        ({"account": "me"}, "unexpected_parameter", "account"),
        ({"kind": "basic"}, "required", "account"),
        ({"kind": "basic", "account": "a:b"}, "bad_text", "account"),
        ({"kind": "header", "account": "X Key"}, "bad_header", "account"),
        ({"kind": "header", "account": "Host"}, "bad_header", "account"),
        ({"kind": "slack"}, "unexpected_parameter", "hosts"),
        ({"place": {"project": str(uuid4())}}, "invalid_place", "place"),
        ({"place": None}, "invalid_place", "place"),
    ],
)
def test_what_is_refused(office, sara, given, code, path):
    response = caller(sara)("POST", ROOT, SHOP | given)
    assert response.status_code == 422, response.content
    assert response.json()["details"] == {"code": code, "path": path} and "MARKER" not in response.content.decode()
    assert not Connection.objects.exists()


@pytest.mark.parametrize(
    "kind, address, code",
    [
        ("slack", HOOK, None),
        ("slack", "https://hooks.slack.com.evil.example/services/x", "bad_slack_address"),
        ("slack", "http://hooks.slack.com/services/x", "bad_slack_address"),
        ("slack", "https://hooks.slack.com:8443/services/x", "bad_slack_address"),
        ("teams", TEAMS_HOOK, None),
        ("teams", "https://prod-1.westeurope.logic.azure.com:443/workflows/a?sig=b", None),
        ("teams", "https://webhook.office.com.evil.example/x", "bad_teams_address"),
        ("teams", "https://evilwebhook.office.com/x", "bad_teams_address"),
    ],
)
def test_the_address_of_a_channel_is_the_secret(office, sara, kind, address, code):
    response = caller(sara)("POST", ROOT, {"kind": kind, "name": "Channel", "secret": address})
    if code:
        assert response.json()["details"] == {"code": code, "path": "secret"}
    else:
        assert response.status_code == 201, response.content
        assert response.json()["hosts"] == [urlsplit(address).hostname] and "MARKER" not in response.content.decode()


def test_no_more_than_fifty(office, sara, monkeypatch):
    monkeypatch.setattr(connections, "LIMIT", 1)
    add(sara)
    assert refusal(caller(sara)("POST", ROOT, SHOP)) == (409, "too_many_connections")


@pytest.mark.parametrize("body", [None, [], "x", {"kind": 1}, {"kind": "bearer", "name": 1}, {"place": "me"}])
def test_whatever_is_sent_is_answered(office, sara, body):
    made, call = add(sara), caller(sara)
    assert 400 <= call("POST", ROOT, body).status_code < 500
    assert 400 <= call("PATCH", f"{ROOT}{made['id']}/", body).status_code < 500
    for end in ("check/", "sign-in/"):
        assert call("POST", f"{ROOT}{made['id']}/{end}", body).status_code < 500


# Who.


def test_one_of_a_person_is_for_that_person_alone(office, sara, lina, boss):
    made = add(sara)
    path = f"{ROOT}{made['id']}/"
    for other in (lina, boss):
        call = caller(other)
        assert listed(other) == []
        for method, end in (("PATCH", ""), ("DELETE", ""), ("POST", "check/"), ("POST", "sign-in/")):
            hidden = call(method, path + end, {"name": "x", "updated_at": made["updated_at"]})
            unknown = call(method, f"{ROOT}{uuid4()}/{end}", {"name": "x", "updated_at": made["updated_at"]})
            assert hidden.status_code == 404 and hidden.json() == unknown.json()
    assert listed(sara) == ["Shop"]


def test_one_of_a_department_or_the_organization_is_for_its_managers(office, sara, boss, workspace):
    with changes.change(workspace.owner) as change:
        it = departments.create(change, code="IT", name_en="IT", name_ar="تقنية المعلومات")
        hr = departments.create(change, code="HR", name_en="HR", name_ar="الموارد البشرية")
    give(office.lina, ["dept.settings.manage"], {"department": it.id})
    give(office.adam, ["dept.settings.manage"], {"department": hr.id})
    of_it, of_all = {"department": str(it.id)}, ORG
    assert add(office.lina, name="IT", place=of_it)["place"] == of_it
    assert add(boss, name="All", place=of_all)["place"] == of_all
    assert (listed(office.lina), listed(office.adam), listed(sara)) == (["IT"], [], [])
    # Who manages the organization's automations manages those of its departments too.
    assert "All" in listed(boss)
    for user, place in ((office.adam, of_it), (sara, of_it), (sara, of_all), (office.lina, of_all)):
        assert caller(user)("POST", ROOT, SHOP | {"place": place}).status_code in (403, 404)
    places = caller(office.lina)("GET", ROOT).json()["places"]
    assert places == [{"place": {"person": True}, "label": "Only me"}, {"place": of_it, "label": "IT"}]


def test_somebody_without_automations_has_none(office):
    call = caller(office.vera)
    shown = call("GET", ROOT).json()
    assert (shown["results"], shown["places"]) == ([], []) and call("POST", ROOT, SHOP).status_code == 403
    assert not Connection.objects.exists()


def test_a_step_takes_only_what_its_author_may_use(office, sara, lina):
    theirs, own = add(lina), add(sara)

    def problems(connection):
        step = node("n2", "http", url="https://api.example.com/", connection=connection)
        rule = draft(sara, office.web, node("n1", "manual"), step)
        told = caller(sara)("GET", f"automation/flows/{rule.id}/").json()["problems"]
        return [(each["code"], each["field"]) for each in told]

    assert problems(own["id"]) == []
    for wrong in (theirs["id"], str(uuid4()), "x"):
        assert [code for code, _ in problems(wrong)] == ["no_connection"], wrong


def test_deleting_one_that_is_used(office, sara, lina, boss):
    made = add(sara)
    step = node("n2", "http", url="https://api.example.com/", connection=made["id"])
    rule = flow(sara, office.web, node("n1", "manual"), step, name="Orders")
    path = f"{ROOT}{made['id']}/"
    refused = caller(sara)("DELETE", path)
    assert refusal(refused) == (409, "connection_in_use")
    assert refused.json()["details"] == {"flows": [{"id": str(rule.id), "name": "Orders"}]}
    assert caller(sara)("DELETE", path + "?force=true").status_code == 204
    told = caller(sara)("GET", f"automation/flows/{rule.id}/").json()["problems"]
    assert [each["code"] for each in told] == ["no_connection"]


# Checking.


@pytest.mark.parametrize(
    "given, says, state, problem",
    [
        ({}, (200, {}, "hi"), "ok", None),
        ({}, (404, {}, ""), "ok", None),
        ({}, (401, {}, {"message": f"bad {WORD}"}), "failed", "refused"),
        ({"kind": "slack", "secret": HOOK}, (400, {}, "no_text"), "ok", None),
        ({"kind": "slack", "secret": HOOK}, (404, {}, "no_service"), "failed", "answered_error"),
        ({"kind": "teams", "secret": TEAMS_HOOK}, (400, {}, ""), "ok", None),
    ],
)
def test_checking(office, sara, net, given, says, state, problem):
    kind = given.get("kind", "bearer")
    body = SHOP | given
    if kind != "bearer":
        del body["hosts"]
    made = caller(sara)("POST", ROOT, body).json()
    net.on(made["hosts"][0], says)
    shown = caller(sara)("POST", f"{ROOT}{made['id']}/check/").json()
    assert (shown["state"], shown["problem"] and shown["problem"]["code"]) == (state, problem) and shown["checked_at"]
    assert "MARKER" not in str(shown) and shown["updated_at"] == made["updated_at"] and len(net.calls) == 1
    # A message would arrive in the channel.
    assert not net.calls[0].body or net.calls[0].json == {}


def test_nothing_is_called_while_an_admin_does_not_allow_it(office, sara, net):
    made = add(sara)
    OrgSettings.objects.update(automation_web=False)
    response = caller(sara)("POST", f"{ROOT}{made['id']}/check/")
    assert response.json()["details"]["code"] == "not_allowed_here" and not net.calls
    assert {kind["why"]["code"] for kind in caller(sara)("GET", ROOT).json()["kinds"]} == {"not_allowed_here"}


# Signing in at Google and Microsoft.

SCOPES = {
    "google": "openid https://www.googleapis.com/auth/spreadsheets https://www.googleapis.com/auth/calendar.events",
    "google_forms": "openid https://www.googleapis.com/auth/forms.body.readonly "
    "https://www.googleapis.com/auth/forms.responses.readonly",
    "microsoft": "https://graph.microsoft.com/Files.ReadWrite.All https://graph.microsoft.com/Calendars.ReadWrite",
}
TOKENS = {"google": "oauth2.googleapis.com", "microsoft": "login.microsoftonline.com"}


@pytest.fixture
def apps(db):
    cache.clear()
    values = {"GOOGLE_CLIENT_ID": "g-app", "MICROSOFT_CLIENT_ID": "m-app", "MICROSOFT_TENANT": "contoso.example"}
    secrets.write({**values, "GOOGLE_CLIENT_SECRET": "MARKER-g", "MICROSOFT_CLIENT_SECRET": "MARKER-m"})


def told(kind, **more):
    claims = base64.urlsafe_b64encode(json.dumps({"email": "sara@example.com"}).encode()).decode().rstrip("=")
    made = {"access_token": "MARKER-a1", "refresh_token": "MARKER-r1", "expires_in": 3600, "scope": SCOPES[kind]}
    return {**made, "id_token": f"a.{claims}.b", **more}


def begin(user, kind):
    """`(connection, what the provider is asked)`"""
    made = caller(user)("POST", ROOT, {"kind": kind, "name": "Mine"}).json()
    response = caller(user)("POST", f"{ROOT}{made['id']}/sign-in/")
    assert response.status_code == 200, response.content
    address = urlsplit(response.json()["url"])
    return made, address, dict(parse_qsl(address.query))


def come_back(user, kind, **query):
    text = "&".join(f"{key}={value}" for key, value in query.items())
    return caller(user)("GET", f"{ROOT}callback/{kind}/?{text}")


@pytest.mark.parametrize("kind", ["google", "microsoft"])
def test_signing_in(office, sara, net, apps, kind):
    made, address, asked = begin(sara, kind)
    assert (made["state"], made["secret_set"]) == ("needs_sign_in", False)
    where = {
        "google": ("accounts.google.com", "/o/oauth2/v2/auth"),
        "microsoft": ("login.microsoftonline.com", "/contoso.example/oauth2/v2.0/authorize"),
    }
    assert (address.scheme, address.hostname, address.path) == ("https", *where[kind])
    assert asked["client_id"] == f"{kind[0]}-app" and asked["redirect_uri"] == f"{BACK}{kind}/"
    assert asked["response_type"] == "code" and asked["code_challenge_method"] == "S256" and len(asked["state"]) > 40
    assert "MARKER" not in address.query

    net.on(TOKENS[kind], told(kind))
    page = come_back(sara, kind, state=asked["state"], code="c1")
    assert page.status_code == 200 and "You are signed in" in page.content.decode()
    [call] = net.calls
    sent = {key: value for key, [value] in parse_qs(call.body.decode()).items()}
    proof = base64.urlsafe_b64encode(hashlib.sha256(sent["code_verifier"].encode()).digest()).decode().rstrip("=")
    assert proof == asked["code_challenge"] and (sent["code"], sent["client_secret"]) == ("c1", f"MARKER-{kind[0]}")
    assert (call.scheme, sent["redirect_uri"]) == ("https", asked["redirect_uri"])

    [shown] = caller(sara)("GET", ROOT).json()["results"]
    assert (shown["state"], shown["account"], shown["secret_set"]) == ("ok", "sara@example.com", True)
    row = Connection.objects.get()
    assert "MARKER" not in row.secret and connections.secret_of(row).headers == {"authorization": "Bearer MARKER-a1"}
    assert AuditEntry.objects.filter(action="connection.signed_in", target_id=made["id"]).exists()
    # Once.
    again = come_back(sara, kind, state=asked["state"], code="c2").content.decode()
    assert "This sign-in has ended" in again and len(net.calls) == 1


def test_a_sign_in_belongs_to_the_person_who_began_it(office, sara, lina, net, apps):
    _, _, asked = begin(sara, "google")
    for user, kind, state in (
        (lina, "google", asked["state"]),
        (sara, "microsoft", asked["state"]),
        (sara, "google", "other"),
        (sara, "google", ""),
    ):
        page = come_back(user, kind, state=state, code="c1")
        assert page.status_code == 200 and "This sign-in has ended" in page.content.decode()
    assert not net.calls and not Connection.objects.get().secret
    # What others tried does not use it up.
    net.on(TOKENS["google"], told("google"))
    assert "You are signed in" in come_back(sara, "google", state=asked["state"], code="c1").content.decode()
    assert caller(sara)("GET", f"{ROOT}callback/other/?state=x").status_code == 404


def test_a_sign_in_stays_out_of_the_log(office, sara, net, apps, caplog, monkeypatch):
    _, _, asked = begin(sara, "google")
    net.on(TOKENS["google"], told("google"))
    for name in logs.LOGGERS:
        caplog.set_level("INFO", logger=name)
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
        # Straight to the test: another one may have set up the loggers above these.
        monkeypatch.setattr(logging.getLogger(name), "handlers", [caplog.handler])
        monkeypatch.setattr(logging.getLogger(name), "propagate", False)
    come_back(sara, "google", state=asked["state"], code="MARKER-code")
    path = f"/api/pz/{ROOT}callback/google/?state={asked['state']}&code=MARKER-code&scope=a"
    logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "10.0.0.1:1", "GET", path, "1.1", 200)
    kept = " ".join(f"{record.getMessage()} {vars(record)}" for record in caplog.records)
    assert "?state=…&code=…&scope=a" in kept and "MARKER" not in kept and asked["state"] not in kept


def test_a_connection_that_is_gone_or_another_kind(office, sara, net, apps):
    made, _, asked = begin(sara, "google")
    change = {"kind": "microsoft", "updated_at": made["updated_at"]}
    assert caller(sara)("PATCH", f"{ROOT}{made['id']}/", change).status_code == 200
    assert "This sign-in has ended" in come_back(sara, "google", state=asked["state"], code="c1").content.decode()
    assert not net.calls


@pytest.mark.parametrize(
    "query, says, code",
    [
        ({"error": "access_denied"}, None, "sign_in_refused"),
        ({"code": "c1"}, {"scope": "openid https://www.googleapis.com/auth/spreadsheets"}, "sign_in_rights_missing"),
        ({"code": "c1"}, {"refresh_token": None}, "sign_in_incomplete"),
        ({"code": "c1"}, (400, {}, {"error": "invalid_grant"}), "sign_in_over"),
        ({"code": "c1"}, (401, {}, {"error": "invalid_client", "error_description": "MARKER"}), "app_refused"),
        ({"code": "c1"}, (500, {}, "MARKER"), "answered_error"),
        ({"code": "c1"}, (307, {"Location": "https://evil.example.com/"}, ""), "wrong_host"),
    ],
)
def test_a_sign_in_that_does_not_work(office, sara, net, apps, query, says, code):
    _, _, asked = begin(sara, "google")
    net.on("evil.example.com", "ok")
    if says is not None:
        net.on(TOKENS["google"], told("google", **says) if isinstance(says, dict) else says)
    page = come_back(sara, "google", state=asked["state"], **query).content.decode()
    assert "The sign-in did not work" in page and texts.problem(code, "en").split(".")[0] in page
    assert "MARKER" not in page and not Connection.objects.get().secret
    assert "evil.example.com" not in {call.host for call in net.calls}


def test_without_an_app_nobody_can_sign_in(office, sara, net):
    cache.clear()
    made = caller(sara)("POST", ROOT, {"kind": "microsoft", "name": "Mine"}).json()
    response = caller(sara)("POST", f"{ROOT}{made['id']}/sign-in/")
    assert response.json()["details"]["code"] == "sign_in_not_set_up"
    kinds = {kind["kind"]: kind for kind in caller(sara)("GET", ROOT).json()["kinds"]}
    assert not kinds["microsoft"]["available"] and kinds["microsoft"]["why"]["code"] == "sign_in_not_set_up"
    assert kinds["bearer"]["available"] and kinds["bearer"]["needs"] == ["hosts", "secret"]
    bearer = add(sara)
    assert caller(sara)("POST", f"{ROOT}{bearer['id']}/sign-in/").status_code == 422


def signed_in(user, kind="google"):
    row = Connection.objects.create(owner=user, kind=kind, name=kind, hosts=list(oauth.PROVIDERS[kind].hosts))
    row.secret, row.state = connections.encrypt_data(oauth._kept(told(kind))), "ok"
    row.save()
    return row


def test_a_token_is_renewed(office, sara, net, apps):
    row = signed_in(sara)
    assert oauth.token(row) == "MARKER-a1" and not net.calls
    with freeze_time(timezone.now() + timedelta(hours=1)):
        # Google keeps the old refresh token, Microsoft gives a new one each time.
        net.on(TOKENS["google"], {"access_token": "MARKER-a2", "expires_in": 3600})
        assert oauth.token(row) == "MARKER-a2" and b"refresh_token=MARKER-r1" in net.calls[0].body
        row.refresh_from_db()
        assert oauth.token(row) == "MARKER-a2" and len(net.calls) == 1
    with freeze_time(timezone.now() + timedelta(hours=3)):
        net.on(TOKENS["google"], {"access_token": "a3", "refresh_token": "MARKER-r3", "expires_in": 3600})
        assert oauth.token(row) == "a3" and b"refresh_token=MARKER-r1" in net.calls[1].body
        row.refresh_from_db()
        assert "MARKER-r3" in connections.decrypt_data(row.secret)


def test_a_right_that_was_taken_back(office, sara, net, apps):
    row = signed_in(sara)
    path = f"{ROOT}{row.id}/check/"
    with freeze_time(timezone.now() + timedelta(hours=2)):
        net.on(TOKENS["google"], (500, {}, ""))
        shown = caller(sara)("POST", path).json()
        # A server that is down says nothing about the right.
        assert (shown["state"], shown["problem"]["code"]) == ("failed", "answered_error")
        net.on(TOKENS["google"], (400, {}, {"error": "invalid_grant"}))
        shown = caller(sara)("POST", path).json()
        assert (shown["state"], shown["problem"]["code"]) == ("needs_sign_in", "connection_needs_sign_in")
        assert caller(sara)("POST", path).json()["details"]["code"] == "connection_needs_sign_in"


# The apps of the organization.


def test_the_app_at_microsoft(office, sara, boss):
    cache.clear()
    call = caller(boss)
    assert caller(sara)("GET", APPS).status_code == 403 and caller(sara)("PUT", APPS, {}).status_code == 403
    empty = call("GET", APPS).json()
    assert empty["microsoft"] == {
        "client_id": "",
        "tenant": "organizations",
        "secret_set": False,
        "callback_address": f"{BACK}microsoft/",
        "ready": False,
    }
    assert empty["google"]["callback_address"] == f"{BACK}google/"
    app = {"client_id": "m-app", "tenant": "contoso.example", "client_secret": "MARKER-m"}
    response = call("PUT", APPS, {"microsoft": app})
    shown = response.json()["microsoft"]
    assert (shown["client_id"], shown["tenant"], shown["secret_set"], shown["ready"]) == (
        "m-app", "contoso.example", True, True,
    )  # fmt: skip
    assert "MARKER" not in response.content.decode()
    assert "MARKER" not in InstanceConfiguration.objects.get(key="MICROSOFT_CLIENT_SECRET").value
    assert call("PUT", APPS, {"microsoft": {"client_id": "m-app"}}).json()["microsoft"]["ready"]
    # The secret goes to the server of that tenant.
    assert not call("PUT", APPS, {"microsoft": {"tenant": "evil.example"}}).json()["microsoft"]["secret_set"]
    logged = AuditEntry.objects.filter(action="automation.apps_changed").order_by("at")
    assert logged[0].after["keys"] == ["MICROSOFT_CLIENT_ID", "MICROSOFT_CLIENT_SECRET", "MICROSOFT_TENANT"]
    assert len(logged) == 2 and "MARKER" not in str([(entry.before, entry.after) for entry in logged])
    for wrong in ({}, {"microsoft": {"tenant": "a/../b"}}, {"microsoft": {"client_id": "a b"}}, {"microsoft": "x"}):
        assert call("PUT", APPS, wrong).status_code == 422, wrong
