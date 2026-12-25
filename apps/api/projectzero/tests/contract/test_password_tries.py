# SPDX-License-Identifier: AGPL-3.0-only

"""Wrong passwords are counted for each account, and nobody learns from an answer whether an address has one."""

import os
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.test import Client
from django.utils import timezone
from django.utils.encoding import smart_bytes
from django.utils.http import urlsafe_base64_encode

from projectzero.org import changes, invitations, password_tasks, password_tries
from projectzero.tests import service_accounts
from projectzero.tests.give import ORG, give
from projectzero.tests.unit.test_mail import configure
from plane.authentication.rate_limit import AuthenticationThrottle
from plane.authentication.views.app.password_management import generate_password_token
from plane.db.models import User
from plane.db.models.session import Session
from plane.license.models import Instance, InstanceAdmin

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("sign_in")]

SARA, OMAR, NOBODY = "sara@example.com", "omar@example.com", "nobody@example.com"
PASSWORD = "Correct-Horse-7-Battery"
WRONG = "AUTHENTICATION_FAILED_SIGN_IN"
TOO_MANY = "RATE_LIMIT_EXCEEDED"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace, settings):
    # The counters outlive a test. With another key they are other counters.
    settings.SECRET_KEY = str(workspace.id)
    monkeypatch.setattr("plane.authentication.rate_limit.authentication_throttle_allows", lambda request: True)
    monkeypatch.setattr("plane.authentication.rate_limit.AuthenticationThrottle.allow_request", lambda *args: True)
    return Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now(), is_setup_done=True
    )


@pytest.fixture(autouse=True)
def people(make_user, installed):
    for email in (SARA, OMAR):
        user = make_user(email)
        user.set_password(PASSWORD)
        user.save()


def browser():
    return Client(headers={"user-agent": "test"})


def sign_in(email=SARA, password=PASSWORD, client=None, url="/auth/sign-in/"):
    """What the browser is told, or None when it is in."""
    answer = (client or browser()).post(url, {"email": email, "password": password})
    return parse_qs(urlsplit(answer["Location"]).query).get("error_message", [None])[0]


def try_often(email=SARA, client=None):
    return {sign_in(email, "wrong", client) for _ in range(password_tries.MOST)}


def test_the_eleventh_try_is_refused_also_with_the_right_password():
    assert try_often() == {WRONG}
    assert sign_in(password="wrong") == sign_in() == TOO_MANY
    assert sign_in(OMAR) is None, "everybody else gets in"


def test_an_address_without_an_account_gets_the_same_answers():
    assert try_often(NOBODY) == {WRONG}
    assert sign_in(NOBODY) == TOO_MANY


def test_a_browser_that_signed_in_before_gets_in_whatever_others_try():
    known = browser()
    assert sign_in(client=known) is None
    known.post("/auth/sign-out/")
    try_often()
    assert sign_in() == TOO_MANY
    assert sign_in(client=known) is None
    # It has a limit too, and does not open the account of somebody else.
    assert try_often(client=known) == {WRONG}
    assert sign_in(client=known) == TOO_MANY
    try_often(OMAR)
    assert sign_in(OMAR, client=known) == TOO_MANY


def test_a_made_up_browser_is_not_known():
    known = browser()
    sign_in(client=known)
    [name] = [name for name in known.cookies if name.startswith("pz_known_")]
    assert known.cookies[name]["httponly"] and SARA not in str(known.cookies)
    try_often()
    stranger = browser()
    stranger.cookies[name] = "made-up:signature"
    assert sign_in(client=stranger) == TOO_MANY


def test_one_password_cannot_be_tried_on_every_account(monkeypatch):
    known = browser()
    assert sign_in(client=known) is None
    monkeypatch.setattr(password_tries, "MOST_OF_AN_ADDRESS", 12)
    assert {sign_in(f"person{n}@example.com") for n in range(12)} == {WRONG}
    assert sign_in(OMAR) == TOO_MANY
    assert sign_in(client=known) is None, "a browser that signed in before gets in"
    elsewhere = Client(headers={"user-agent": "test"}, REMOTE_ADDR="192.0.2.7")
    assert sign_in(OMAR, client=elsewhere) is None, "and so does everybody at another address"


def test_a_locked_account_does_not_lock_the_address(monkeypatch):
    monkeypatch.setattr(password_tries, "MOST_OF_AN_ADDRESS", 12)
    try_often()
    assert {sign_in() for _ in range(5)} == {TOO_MANY}
    assert sign_in(OMAR) is None


def test_right_passwords_do_not_count(monkeypatch):
    monkeypatch.setattr(password_tries, "MOST_OF_AN_ADDRESS", 5)
    for _ in range(password_tries.MOST + 1):
        assert sign_in() is None


def test_an_office_can_sign_in_on_its_first_day():
    assert AuthenticationThrottle.rate == os.environ.get("AUTHENTICATION_RATE_LIMIT", "60/minute")


def test_the_console_counts_the_same_account(installed):
    InstanceAdmin.objects.create(instance=installed, user=User.objects.get(email=SARA), role=20)
    console = "/api/instances/admins/sign-in/"
    assert {sign_in(password="wrong", url=console) for _ in range(5)} == {"ADMIN_AUTHENTICATION_FAILED"}
    assert {sign_in(password="wrong") for _ in range(5)} == {WRONG}
    assert sign_in(url=console) == sign_in() == TOO_MANY


class TestTheSameAnswer:
    def check(self, email, invitation=""):
        body = {"email": email, "invitation": invitation}
        answer = browser().post("/auth/email-check/", body, content_type="application/json")
        assert answer.status_code == 200
        return answer.json()

    def register(self, email, invitation=""):
        form = {"email": email, "password": PASSWORD, "invitation": invitation}
        return browser().post("/auth/sign-up/", form)["Location"].replace(email.partition("@")[0], "somebody")

    def test_for_the_check_of_an_address(self):
        User.objects.filter(email=OMAR).update(is_password_autoset=True)
        configure(EMAIL_HOST="relay.example.com", ENABLE_MAGIC_LINK_LOGIN="1")
        assert self.check(SARA) == self.check(OMAR) == self.check(NOBODY) == {"existing": True, "status": "CREDENTIAL"}

    def test_for_a_new_account(self):
        assert self.register(SARA) == self.register(NOBODY)
        assert "SIGNUP_DISABLED" in self.register(NOBODY)

    def test_only_the_invitation_tells(self, make_user):
        huda = make_user("huda@example.com")
        give(huda, "admin", ORG)
        with changes.change(huda) as ch:
            _, link = invitations.invite(ch, NOBODY, {})
        secret = link.partition("#invitation=")[2]
        assert self.check(NOBODY, secret)["existing"] is False
        assert self.check(NOBODY, "guessed")["existing"] is self.check(SARA, secret)["existing"] is True
        assert self.register(SARA, secret) == self.register(NOBODY, "guessed")
        assert "error" not in self.register(NOBODY, secret)

    def test_for_a_forgotten_password(self, monkeypatch):
        queued, sent = [], []
        monkeypatch.setattr(password_tasks.send_reset_link, "delay", lambda *given: queued.append(given))
        monkeypatch.setattr(password_tasks, "forgot_password", lambda *given: sent.append(given))
        configure(EMAIL_HOST="relay.example.com")
        answers = [browser().post("/auth/forgot-password/", {"email": email}) for email in ("Sara@example.com", NOBODY)]
        assert {(answer.status_code, answer.content) for answer in answers} == {(200, answers[0].content)}
        assert [email for email, _ in queued] == [SARA, NOBODY], "the view does not look for the account"

        for given in queued:
            password_tasks.send_reset_link(*given)
        [(_, email, _, token, site)] = sent
        assert (email, site) == (SARA, "http://localhost:3000")
        assert PasswordResetTokenGenerator().check_token(User.objects.get(email=SARA), token)


@pytest.mark.feature("access")
def test_nobody_signs_in_as_a_service_account(monkeypatch):
    """It answers like an address without an account, and no email leaves for it."""
    shop, sent = service_accounts.make(User.objects.get(email=SARA)), []
    monkeypatch.setattr(password_tasks.send_reset_link, "delay", password_tasks.send_reset_link)
    monkeypatch.setattr(password_tasks, "forgot_password", lambda name, email, *_: sent.append(email))
    configure(EMAIL_HOST="relay.example.com")
    assert shop.is_bot and not shop.has_usable_password() and shop.email.endswith(".invalid")
    for email in (shop.email, SARA):
        assert browser().post("/auth/forgot-password/", {"email": email}).status_code == 200
    assert sent == [SARA]

    uid, link = generate_password_token(shop)
    nobody = urlsafe_base64_encode(smart_bytes("11111111-1111-4111-8111-111111111111"))
    answers = [
        browser().post(f"/auth/reset-password/{id}/{link}/", {"password": PASSWORD})["Location"] for id in (uid, nobody)
    ]
    assert answers[0] == answers[1] and "INVALID_PASSWORD_TOKEN" in answers[0]
    assert sign_in(shop.email) == sign_in(NOBODY) == WRONG
    # Not even with a password that somebody got into the database.
    shop.set_password(PASSWORD)
    shop.save()
    assert sign_in(shop.email) and not Session.objects.exists()
    assert sign_in(SARA) is None and Session.objects.exists()
