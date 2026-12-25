# SPDX-License-Identifier: AGPL-3.0-only

import json
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from django.core import signing
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from projectzero.core import i18n, secrets
from projectzero.core.audit_models import AuditEntry
from projectzero.org.models import Grant, Provider
from projectzero.org.views import signin_test
from projectzero.tests.give import ORG, give, take
from projectzero.tests.unit.test_mail import configure
from plane.celery import app
from plane.db.models import Account, Session, User
from plane.license.models import Instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

URL = "/api/pz/settings/sign-in/"
CALLBACK = "/auth/google/callback/"
SETTINGS = {"client_id": "client-1", "client_secret": "MARKER-1", "allowed_domains": ["example.org"]}
HUDA = "huda@example.org"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace):
    cache.clear()
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
    configure(IS_GOOGLE_ENABLED="0", ENABLE_EMAIL_PASSWORD="1", GOOGLE_CLIENT_ID="")
    Instance.objects.create(
        instance_name="x", instance_id="y", current_version="x", last_checked_at=timezone.now(), is_setup_done=True
    )


class Google:
    """Answers in place of Google. `client` and `callback` are what it knows, `person` is who signs in there."""

    def __init__(self):
        self.client, self.callback, self.is_down = ("client-1", "MARKER-1"), f"http://testserver{CALLBACK}", False
        self.person = {"id": "google-1", "email": HUDA, "verified_email": True, "hd": "example.org"}
        self.codes, self.asked = {"good"}, []

    def __call__(self, method, url, timeout, data=None, headers=None):
        assert timeout
        self.asked.append(url)
        if self.is_down:
            raise requests.ConnectionError()
        status, told = self._token(data) if url == "https://oauth2.googleapis.com/token" else (200, self.person)
        answer = requests.Response()
        answer.status_code, answer._content = status, json.dumps(told).encode()
        return answer

    def _token(self, data):
        if data["client_id"] != self.client[0]:
            return 401, {"error": "invalid_client", "error_description": "The OAuth client was not found."}
        if data["client_secret"] != self.client[1]:
            return 401, {"error": "invalid_client", "error_description": "Unauthorized"}
        if data["redirect_uri"] != self.callback:
            return 400, {"error": "redirect_uri_mismatch", "error_description": "Bad Request"}
        if data["code"] not in self.codes:
            return 400, {"error": "invalid_grant", "error_description": "Malformed auth code."}
        return 200, {"access_token": "token", "expires_in": 3599}


@pytest.fixture(autouse=True)
def google(monkeypatch):
    google = Google()
    monkeypatch.setattr(requests, "request", google)
    return google


@pytest.fixture
def huda(workspace, make_user):
    person = make_user(HUDA, is_password_autoset=False)
    person.set_password("Correct-Horse-7-Battery")
    person.save()
    give(person, "admin", ORG)
    return person


class Caller:
    """Gives the parsed answer, and fails when the secret is in it."""

    def __init__(self, user):
        self.client = Client(headers={"user-agent": "test"})
        self.client.force_login(user)

    def __call__(self, method, url="", body=None, status=200):
        answer = self.client.generic(method, URL + url, json.dumps(body or {}), content_type="application/json")
        assert answer.status_code == status, answer.content
        assert "MARKER" not in answer.content.decode()
        return answer.json()

    def come_back(self, address, **given):
        """From the address at Google to ours, as the browser does."""
        state = parse_qs(urlsplit(address).query)["state"][0]
        return self.client.get(CALLBACK, {"state": state, **({"code": "good"} | given)})

    def run_test(self, **given):
        """The whole test. Returns what the page shows afterwards."""
        answer = self("POST", "google/test/")
        if answer["address"]:
            page = self.come_back(answer["address"], **given)
            assert page.status_code == 200 and "MARKER" not in page.content.decode()
        return self("GET", "google/")["last_test"]


@pytest.fixture
def call(huda):
    return Caller(huda)


@pytest.fixture
def ready(call):
    """Google is set and its test has passed."""
    call("PUT", "google/", SETTINGS)
    assert call.run_test()["ok"]
    return call


def explained(key, locale="en"):
    return i18n.t(f"signin.{key}", locale)


def test_only_who_manages_sign_in_opens_it(make_user):
    other = make_user("sara@example.org")
    give(other, ["org.people.manage", "org.email.manage", "org.settings.manage"], ORG)
    call = Caller(other)
    for method, url in [("GET", ""), ("GET", "google/"), ("PUT", "google/"), ("POST", "google/test/"), ("GET", "x/")]:
        assert call(method, url, status=403)["code"] == "forbidden"
        assert Client().generic(method, URL + url).status_code == 401
    assert not Provider.objects.exists()


@pytest.mark.feature("sign_in")
def test_the_settings_are_saved_and_the_secret_is_never_shown(call):
    body = SETTINGS | {"allowed_domains": ["Example.org", "example.com", "example.org"]}
    saved = call("PUT", "google/", body)
    assert saved == {
        "provider": "google",
        "enabled": False,
        "client_id": "client-1",
        "secret_set": True,
        "allowed_domains": ["example.com", "example.org"],
        "callback_address": "http://testserver/auth/google/callback/",
        "last_test": None,
        "fixed_by": {},
    }
    both = call("GET")
    password = {"provider": "password", "enabled": True, "last_test": None, "fixed_by": {}}
    assert both == {"results": [saved, password]}
    assert secrets.get_value("GOOGLE_CLIENT_SECRET") == "MARKER-1"

    assert call("PUT", "google/", {"client_secret": "", "allowed_domains": ["example.org"]})["secret_set"]
    assert secrets.get_value("GOOGLE_CLIENT_SECRET") == "MARKER-1", "an empty one keeps the stored one"
    changed = call("PUT", "google/", {"client_id": "client-2"})
    assert (changed["client_id"], changed["secret_set"]) == ("client-2", False), "it belonged to the old client"


def test_what_the_file_on_the_server_decides_is_shown_and_locked(call, settings, monkeypatch):
    monkeypatch.setenv("IS_GOOGLE_ENABLED", "1")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "from-the-file")
    settings.SKIP_ENV_VAR = False
    shown = call("GET", "google/")
    assert (shown["enabled"], shown["client_id"]) == (True, "from-the-file")
    assert shown["fixed_by"] == {
        "enabled": "IS_GOOGLE_ENABLED",
        "client_id": "GOOGLE_CLIENT_ID",
        "client_secret": "GOOGLE_CLIENT_SECRET",
    }
    for change in ({"enabled": False}, {"client_id": "client-2"}):
        assert call("PUT", "google/", change, status=409)["code"] == "fixed_by_file"
    assert call("PUT", "google/", {"allowed_domains": ["example.org"]})["allowed_domains"] == ["example.org"]


@pytest.mark.parametrize("domain", ["", "@example.org", "example", "example.org/x", "*.example.org", "a b.org", 5])
def test_only_domains_are_approved(call, domain):
    fields = call("PUT", "google/", {"allowed_domains": [domain]}, status=422)["details"]["fields"]
    assert list(fields) == ["allowed_domains"]


def test_there_are_two_methods(call):
    for method, url in (("GET", "github/"), ("PUT", "email/"), ("POST", "saml/test/")):
        assert call(method, url, status=404)["code"] == "not_found"


@pytest.mark.feature("sign_in")
class TestSwitching:
    def test_google_goes_on_only_after_a_test_of_these_settings(self, call):
        refused = call("PUT", "google/", SETTINGS | {"enabled": True}, status=409)
        assert (refused["code"], refused["message"]) == ("untested", explained("untested"))
        assert call("GET", "google/")["client_id"] == "", "nothing of it was saved"

        call("PUT", "google/", SETTINGS)
        call("PUT", "google/", {"enabled": True}, status=409)
        assert call.run_test()["ok"]
        assert call("PUT", "google/", {"enabled": True})["enabled"]
        assert Client().get("/api/instances/").json()["config"]["is_google_enabled"] is True

    @pytest.mark.parametrize(
        "change", [{"client_id": "client-2", "client_secret": "MARKER-1"}, {"client_secret": "MARKER-2"}]
    )
    def test_after_a_change_the_old_test_no_longer_counts(self, ready, change):
        assert ready("PUT", "google/", change)["last_test"] is None
        assert ready("PUT", "google/", {"enabled": True}, status=409)["code"] == "untested"

    def test_what_is_on_keeps_the_settings_that_were_tested(self, ready):
        ready("PUT", "google/", {"enabled": True})
        domains = {"allowed_domains": ["example.com", "example.org"]}
        assert ready("PUT", "google/", domains, status=409)["code"] == "untested"
        assert ready("GET", "google/")["allowed_domains"] == ["example.org"]
        assert ready("PUT", "google/", SETTINGS | {"enabled": True})["enabled"], "nothing is different"
        assert ready("PUT", "google/", domains | {"enabled": False})["enabled"] is False
        assert ready.run_test()["ok"] and ready("PUT", "google/", {"enabled": True})["enabled"]

    def test_the_last_method_stays_on(self, call):
        refused = call("PUT", "password/", {"enabled": False}, status=409)
        assert (refused["code"], refused["message"]) == ("last_method", explained("last_method"))
        configure(IS_GOOGLE_ENABLED="1")
        assert call("PUT", "password/", {"enabled": False}, status=409)["code"] == "last_method", "Google is not set"

        configure(IS_GOOGLE_ENABLED="0")
        call("PUT", "google/", SETTINGS)
        assert call.run_test()["ok"]
        call("PUT", "google/", {"enabled": True})
        assert call("PUT", "password/", {"enabled": False})["enabled"] is False
        assert call("PUT", "google/", {"enabled": False}, status=409)["code"] == "last_method"
        assert call("GET", "google/")["enabled"] is True

    def test_a_password_goes_on_again_when_its_tester_has_one(self, ready, huda):
        ready("PUT", "google/", {"enabled": True})
        ready("PUT", "password/", {"enabled": False})
        assert ready("PUT", "password/", {"enabled": True}, status=409)["code"] == "untested"

        User.objects.filter(id=huda.id).update(is_password_autoset=True)
        failed = ready("POST", "password/test/")
        assert (failed["address"], failed["last_test"]["ok"]) == (None, False)
        assert failed["last_test"]["explanation"] == explained("no_password")
        assert ready("PUT", "password/", {"enabled": True}, status=409)["code"] == "untested"

        User.objects.filter(id=huda.id).update(is_password_autoset=False)
        passed = ready("POST", "password/test/")
        assert passed["last_test"] | {"at": ""} == {"at": "", "ok": True, "explanation": None}
        assert ready("PUT", "password/", {"enabled": True})["enabled"]

    def test_the_console_and_the_page_show_the_same(self, ready, console):
        configurations = "/api/instances/configurations/"
        console["admin"].patch(configurations, {"IS_GOOGLE_ENABLED": "1"}, content_type="application/json")
        assert ready("GET", "google/")["enabled"] is True
        entry = AuditEntry.objects.get(action="instance.configuration_changed")
        assert entry.after == {"keys": ["IS_GOOGLE_ENABLED"]}
        ready("PUT", "google/", {"enabled": False})
        shown = {row["key"]: row["value"] for row in console["admin"].get(configurations).json()}
        assert shown["IS_GOOGLE_ENABLED"] == "0"


@pytest.mark.feature("sign_in")
class TestTheTest:
    def test_it_signs_nobody_in_and_creates_nothing(self, call, huda, google):
        call("PUT", "google/", SETTINGS)
        google.person |= {"email": "new@example.org", "id": "google-9"}
        before = [list(model.objects.order_by("pk").values_list("pk")) for model in (User, Session, Account)]
        started = call("POST", "google/test/")
        assert started["last_test"] is None
        asked = parse_qs(urlsplit(started["address"]).query)
        assert started["address"].startswith("https://accounts.google.com/o/oauth2/v2/auth?")
        assert (asked["client_id"], asked["redirect_uri"]) == (["client-1"], [f"http://testserver{CALLBACK}"])

        page = call.come_back(started["address"])
        assert explained("test_passed") in page.content.decode() and "no-store" in page["Cache-Control"]
        assert before == [list(model.objects.order_by("pk").values_list("pk")) for model in (User, Session, Account)]
        assert call.client.get("/api/users/me/").json()["email"] == HUDA, "still the same person"
        shown = call("GET", "google/")
        assert (shown["last_test"]["ok"], shown["last_test"]["explanation"]) == (True, None)

    @pytest.mark.parametrize(
        ("change", "problem"),
        [
            ({"client": ("another", "MARKER-1")}, "client_not_found"),
            ({"client": ("client-1", "another")}, "secret_refused"),
            ({"callback": "https://desk.example.org/auth/google/callback/"}, "callback_refused"),
            ({"is_down": True}, "not_reachable"),
        ],
    )
    def test_what_google_would_refuse_on_a_page_of_its_own_is_said_at_once(self, call, google, change, problem):
        call("PUT", "google/", SETTINGS)
        vars(google).update(change)
        answer = call("POST", "google/test/")
        assert answer["address"] is None
        assert (answer["last_test"]["ok"], answer["last_test"]["explanation"]) == (False, explained(problem))
        assert call("GET", "google/")["last_test"] == answer["last_test"]

    @pytest.mark.parametrize(
        ("person", "given", "problem"),
        [
            ({"hd": "example.net", "email": "huda@example.net"}, {}, "domain_not_allowed"),
            ({"hd": None}, {}, "domain_not_allowed"),
            ({"email": "huda@example.net"}, {}, "domain_not_allowed"),
            ({"verified_email": False}, {}, "email_not_verified"),
            ({}, {"code": "", "error": "access_denied"}, "not_finished"),
            ({}, {"code": "bad"}, "not_finished"),
        ],
    )
    def test_what_goes_wrong_at_the_end_is_explained(self, ready, huda, google, person, given, problem):
        huda.profile.language = "ar"
        huda.profile.save()
        google.person |= person
        started = ready("POST", "google/test/")
        page = ready.come_back(started["address"], **given).content.decode()
        assert 'dir="rtl"' in page and explained("test_failed", "ar") in page and explained(problem, "ar") in page
        last = ready("GET", "google/")["last_test"]
        assert (last["ok"], last["explanation"]) == (False, explained(problem, "ar"))
        assert ready("PUT", "google/", {"enabled": True}, status=409)["code"] == "untested"

    def test_it_needs_settings(self, call, google):
        call("PUT", "google/", SETTINGS | {"allowed_domains": []})
        refused = call("POST", "google/test/", status=409)
        assert (refused["code"], refused["message"]) == ("incomplete", explained("incomplete"))
        assert google.asked == []

    def test_it_works_once_for_the_person_who_started_it(self, call, huda, make_user, google, monkeypatch):
        """And whatever is wrong with it, Plane's sign-in never gets to see it."""
        give(make_user("omar@example.org"), "admin", ORG)
        call("PUT", "google/", SETTINGS)
        configure(IS_GOOGLE_ENABLED="1")
        omar = Caller(User.objects.get(email="omar@example.org"))
        stranger = Client(headers={"user-agent": "test"})
        forged = signin_test.MARK + signing.dumps(str(huda.id), salt="another")

        def ended(client, state):
            asked = len(google.asked)
            page = client.get(CALLBACK, {"state": state, "code": "good"})
            assert page.status_code == 200 and explained("test_over") in page.content.decode()
            assert len(google.asked) == asked and not Account.objects.exists()

        state = parse_qs(urlsplit(call("POST", "google/test/")["address"]).query)["state"][0]
        for client in (omar.client, stranger):
            ended(client, state)
        assert stranger.get("/api/users/me/").status_code == 401
        for wrong in (forged, signin_test.MARK, state + "x"):
            ended(call.client, wrong)
        assert Provider.objects.get(provider="google").last_test_at is None

        assert call.client.get(CALLBACK, {"state": state, "code": "good"}).status_code == 200
        assert call("GET", "google/")["last_test"]["ok"]
        ended(call.client, state)
        assert call("GET", "google/")["last_test"]["ok"], "opening the page again changes nothing"

        state = parse_qs(urlsplit(call("POST", "google/test/")["address"]).query)["state"][0]
        monkeypatch.setattr(signin_test, "SECONDS_TO_FINISH", -1)
        ended(call.client, state)

    def test_a_right_that_is_gone_ends_it(self, call):
        call("PUT", "google/", SETTINGS)
        address = call("POST", "google/test/")["address"]
        take(Grant.objects.get())
        assert explained("test_over") in call.come_back(address).content.decode()

    def test_settings_changed_meanwhile_are_not_tested(self, call, google):
        call("PUT", "google/", SETTINGS)
        address = call("POST", "google/test/")["address"]
        call("PUT", "google/", {"client_secret": "MARKER-2"})
        call.come_back(address)
        last = call("GET", "google/")["last_test"]
        assert (last["ok"], last["explanation"]) == (False, explained("secret_refused"))


@pytest.mark.feature("sign_in")
def test_a_real_sign_in_follows_the_saved_domains(ready, huda, google, monkeypatch):
    ready("PUT", "google/", {"enabled": True})
    monkeypatch.setattr(requests, "post", lambda url, **what: google("POST", url, **what))
    monkeypatch.setattr(requests, "get", lambda url, **what: google("GET", url, **what))

    def sign_in():
        client = Client(headers={"user-agent": "test"})
        state = parse_qs(urlsplit(client.get("/auth/google/")["Location"]).query)["state"][0]
        assert not state.startswith(signin_test.MARK)
        return client.get(CALLBACK, {"state": state, "code": "good"})["Location"]

    assert sign_in() == "http://localhost:3000"
    assert Account.objects.get().user == huda
    google.person |= {"hd": "example.com", "email": "huda@example.com"}
    assert "DOMAIN_NOT_ALLOWED" in sign_in()


@pytest.mark.feature("audit")
def test_a_change_is_recorded_without_the_secret(ready, huda):
    ready("PUT", "google/", {"enabled": True})
    ready("PUT", "google/", {"enabled": True})
    first, second = AuditEntry.objects.filter(action="signin.settings_changed").order_by("id")
    assert (first.actor_id, first.target_type) == (huda.id, "signin")
    assert first.before == {"provider": "google", "enabled": False, "domains": []}
    assert first.after == {
        "provider": "google",
        "enabled": False,
        "domains": ["example.org"],
        "keys": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"],
    }
    assert second.after["enabled"] is True and second.after["keys"] == ["IS_GOOGLE_ENABLED"]
    assert "MARKER" not in str(list(AuditEntry.objects.values())) + str(list(Provider.objects.values()))
