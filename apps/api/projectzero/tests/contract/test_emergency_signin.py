# SPDX-License-Identifier: AGPL-3.0-only

from base64 import b32decode
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from urllib.parse import parse_qs, urlsplit

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client, RequestFactory
from django.utils import timezone
from freezegun import freeze_time

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import not_found_response
from projectzero.org import people, projector, totp
from projectzero.org.models import Totp
from projectzero.tests.give import ORG, give
from plane.db.models import Project, User, WorkspaceMember
from plane.license.models import Instance, InstanceAdmin
from plane.settings.redis import redis_instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("sign_in")]

SIGN_IN = "/api/instances/admins/sign-in/"
ME = "/api/instances/admins/me/"
EMAIL = "emergency@example.com"
PASSWORD = "Correct-Horse-7-Battery"
NOW = "2026-12-17 10:00:10"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace):
    monkeypatch.setattr("plane.authentication.rate_limit.authentication_throttle_allows", lambda request: True)
    return Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now()
    )


def run(email=EMAIL):
    """What `pz_emergency_account` prints: the secret, the recovery codes and the password of a new account."""
    out = StringIO()
    call_command("pz_emergency_account", email=email, stdout=out)
    lines = out.getvalue().splitlines()
    [address] = [line for line in lines if line.startswith("otpauth://")]
    password = next((line.removeprefix("Password: ") for line in lines if line.startswith("Password: ")), None)
    secret = parse_qs(urlsplit(address).query)["secret"][0]
    return address, secret, lines[-totp.RECOVERY_CODES :], password


@pytest.fixture
def account():
    """The account of a new installation: (user, code of now plus some steps, recovery codes, password)."""
    _, secret, recovery, password = run()
    return User.objects.get(email=EMAIL), lambda steps=0: code(secret, steps), recovery, password


@pytest.fixture
def admin(make_user, installed):
    """The account that a running installation has already. It belongs to somebody who works here."""
    user = make_user("admin@example.com", display_name="Admin")
    user.set_password(PASSWORD)
    user.save()
    InstanceAdmin.objects.create(instance=installed, user=user, role=20)
    return user


def code(secret, steps=0):
    return totp.code_at(b32decode(secret), int(timezone.now().timestamp()) // 30 + steps)


def sign_in(email, password, code=None, client=None):
    """The browser, and the error that it is shown or None."""
    client = client or Client()
    body = {"email": email, "password": password} | ({} if code is None else {"code": code})
    address = urlsplit(client.post(SIGN_IN, body)["Location"])
    told = {key: values[0] for key, values in parse_qs(address.query).items()}
    if told:
        assert address.path == "/admin/" and told.keys() == {"error_code", "error_message", "email"}
        assert client.get(ME).status_code == 401
        return client, told["error_message"]
    assert address.path == "/admin/general/"
    assert client.get(ME).json()["email"] == email
    return client, None


def problem(*args, **kwargs):
    return sign_in(*args, **kwargs)[1]


def logged():
    rows = AuditEntry.objects.filter(action__startswith="emergency_signin.").order_by("id")
    return [(row.action.removeprefix("emergency_signin."), (row.after or {}).get("wrong")) for row in rows]


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (59, "287082"),
        (1111111109, "081804"),
        (1111111111, "050471"),
        (1234567890, "005924"),
        (2000000000, "279037"),
        (20000000000, "353130"),
    ],
)
def test_codes_are_those_of_rfc_6238(seconds, expected):
    assert totp.code_at(b"12345678901234567890", seconds // 30) == expected


def test_a_new_account_needs_password_and_code(account):
    user, now, _, password = account
    with freeze_time(NOW):
        assert problem(EMAIL, password) == "CODE_REQUIRED"
        assert problem(EMAIL, "wrong", now()) == "ADMIN_AUTHENTICATION_FAILED"
        assert problem(EMAIL, password, now(3)) == "CODE_INVALID"
        assert problem(EMAIL, password, f" {now()[:3]} {now()[3:]}") is None
        assert problem(EMAIL, password, now()) == "CODE_INVALID", "used already"
    assert logged() == [
        ("factor_set", None),
        ("failed", "code"),
        ("failed", "password"),
        ("failed", "code"),
        ("succeeded", None),
        ("failed", "code"),
    ]
    assert AuditEntry.objects.get(action="emergency_signin.succeeded").actor_id == user.id


def test_a_code_works_half_a_minute_around_its_time_and_never_after_a_later_one(account):
    _, now, _, password = account
    with freeze_time(NOW):
        assert problem(EMAIL, password, now(-2)) == "CODE_INVALID"
        assert problem(EMAIL, password, now(-1)) is None
        assert problem(EMAIL, password, now(1)) is None
        assert problem(EMAIL, password, now()) == "CODE_INVALID", "the one before the code that was used"
        assert problem(EMAIL, password, now(2)) == "CODE_INVALID"


def test_a_recovery_code_works_once(account):
    _, _, recovery, password = account
    assert len(set(recovery)) == 10
    assert problem(EMAIL, password, recovery[3]) is None
    assert problem(EMAIL, password, recovery[3]) == "CODE_INVALID"
    assert problem(EMAIL, password, recovery[4].lower().replace("-", " ")) is None
    assert logged()[1:3] == [("recovery_code_used", None), ("succeeded", None)]
    assert len(Totp.objects.get().recovery_hashes) == 8


def test_five_wrong_codes_in_ten_minutes_lock_the_account(account):
    user, now, recovery, password = account
    with freeze_time(NOW) as clock:
        for _ in range(4):
            assert problem(EMAIL, password, "000000x") == "CODE_INVALID"
        clock.tick(timedelta(minutes=10))
        assert problem(EMAIL, password, "000000x") == "CODE_INVALID", "the first four are too long ago"
        assert problem(EMAIL, password, now()) is None
        for _ in range(4):
            assert problem(EMAIL, password, "000000x") == "CODE_INVALID"
        for right in (now(1), recovery[0], None):
            assert problem(EMAIL, password, right) == "ACCOUNT_LOCKED"
        assert problem(EMAIL, "wrong", now(1)) == "ADMIN_AUTHENTICATION_FAILED", "says nothing to who has no password"

        locked = totp._locked(user)
        assert 890 < redis_instance().ttl(locked) <= 900
        redis_instance().delete(locked)  # what the server does after a quarter of an hour
        assert problem(EMAIL, password, now(1)) is None


class TestAtTheSameMoment:
    """Not in one transaction with the test, so that the attempts see each other."""

    @staticmethod
    def together(user, codes):
        def use(code):
            try:
                return totp.check(user, code)
            finally:
                connection.close()

        with ThreadPoolExecutor(len(codes)) as pool:
            return sorted(map(str, pool.map(use, codes)))

    @pytest.mark.django_db(transaction=True)
    def test_five_wrong_codes_are_all_that_is_looked_at(self, account):
        outcome = self.together(account[0], [f"{each:06}x" for each in range(8)])
        assert outcome == ["ACCOUNT_LOCKED"] * 3 + ["CODE_INVALID"] * 5

    @pytest.mark.django_db(transaction=True)
    def test_a_code_lets_one_in(self, account):
        user, now, recovery, _ = account
        assert self.together(user, [now(1)] * 4) == ["CODE_INVALID"] * 3 + ["None"]
        redis_instance().delete(totp._wrong(user))
        assert self.together(user, [recovery[0]] * 4) == ["CODE_INVALID"] * 3 + ["recovery_code"]


def test_no_answer_tells_whether_an_address_has_an_account(account, make_user):
    sara = make_user("sara@example.com")
    sara.set_password(PASSWORD)
    sara.save()
    make_user("gone@example.com", is_active=False)
    answers = set()
    for email, password in (
        ("nobody@example.com", PASSWORD),
        ("gone@example.com", PASSWORD),
        ("sara@example.com", "wrong"),
        ("sara@example.com", PASSWORD),
        (EMAIL, PASSWORD),
    ):
        response = Client().post(SIGN_IN, {"email": email, "password": password, "code": "123456"})
        answers.add((response.status_code, response["Location"].replace(email.replace("@", "%40"), "")))
    assert len(answers) == 1 and "ADMIN_AUTHENTICATION_FAILED" in str(answers)


class TestAnAccountThatIsThereAlready:
    def test_signs_in_as_before_until_it_has_a_factor(self, admin):
        assert problem(admin.email, PASSWORD) is None
        assert problem(admin.email, "wrong") == "ADMIN_AUTHENTICATION_FAILED"
        assert logged() == [("succeeded", None), ("failed", "password")]

    def test_gets_the_factor_and_stays_what_it_is(self, admin):
        give(admin, "admin", ORG)
        _, secret, _, password = run(admin.email)
        assert password is None
        assert problem(admin.email, PASSWORD) == "CODE_REQUIRED"
        assert problem(admin.email, PASSWORD, code(secret)) is None
        assert people.active().contains(admin)
        assert WorkspaceMember.objects.filter(member=admin, is_active=True).exists()
        web = Client()
        web.force_login(admin)
        assert web.get("/api/workspaces/northwind/members/").status_code == 200

    def test_a_session_without_the_code_does_not_open_the_console(self, admin, installed):
        """The session of the ordinary sign-in page is kept in the same table, and only the cookie has another name."""
        web = Client()
        web.force_login(admin)
        web.cookies[settings.ADMIN_SESSION_COOKIE_NAME] = web.cookies[settings.SESSION_COOKIE_NAME].value
        assert web.get(ME).status_code == 200
        run(admin.email)
        for method, url in (
            ("GET", ME),
            ("GET", "/api/instances/configurations/"),
            ("PATCH", "/api/instances/configurations/"),
            ("PATCH", "/api/instances/"),
        ):
            response = web.generic(method, url, '{"instance_name": "Mine"}', "application/json")
            assert response.status_code in (401, 403), f"{method} {url}"
        assert web.get("/api/instances/").json()["instance"].keys() == {
            "is_setup_done",
            "needs_setup",
            "workspaces_exist",
        }
        installed.refresh_from_db()
        assert installed.instance_name == "x"
        assert web.get("/api/users/me/").status_code == 200, "their work goes on"

    def test_a_new_factor_ends_the_sessions_of_the_old_one_and_the_lock(self, admin):
        _, old, old_recovery, _ = run(admin.email)
        console, _ = sign_in(admin.email, PASSWORD, code(old))
        for _ in range(5):
            problem(admin.email, PASSWORD, "000000x")
        assert problem(admin.email, PASSWORD, code(old, 1)) == "ACCOUNT_LOCKED"
        _, new, _, _ = run(admin.email)
        assert console.get(ME).status_code == 401
        for gone in (code(old, 1), old_recovery[0]):
            assert problem(admin.email, PASSWORD, gone) == "CODE_INVALID"
        assert problem(admin.email, PASSWORD, code(new)) is None


def test_the_console_has_one_account(admin, make_user, installed):
    with pytest.raises(CommandError, match="already has an account, admin@example.com"):
        run()
    InstanceAdmin.objects.all().delete()
    with pytest.raises(CommandError, match="belongs to somebody"):
        run(make_user("sara@example.com").email)
    assert not InstanceAdmin.objects.exists() and not Totp.objects.exists()
    run()
    assert InstanceAdmin.objects.get().user.email == EMAIL
    installed.refresh_from_db()
    assert installed.is_setup_done


def test_what_is_stored_cannot_be_used(account):
    address, secret, recovery, _ = run()
    factor = Totp.objects.get()
    assert secret not in factor.secret_encrypted and len(b32decode(secret)) == 20
    stored = " ".join(factor.recovery_hashes)
    assert not any(code in stored or code.replace("-", "") in stored for code in recovery)
    assert address.startswith("otpauth://totp/ProjectZero:emergency%40example.com?")
    assert "&issuer=ProjectZero&algorithm=SHA1&digits=6&period=30" in address


def test_a_secret_that_can_no_longer_be_read_lets_nobody_in(account, settings):
    _, _, recovery, password = account
    settings.SECRET_KEY = "another-" * 8
    step = int(timezone.now().timestamp()) // 30
    assert problem(EMAIL, password, totp.code_at(b"", step)) == "CODE_INVALID"
    assert problem(EMAIL, password, recovery[0]) is None


def test_the_account_reads_nothing_and_is_in_no_list(account, workspace, make_user):
    user, now, _, password = account
    projector.reconcile()
    assert not WorkspaceMember.objects.filter(member=user).exists()
    web = Project.objects.create(name="Web", identifier="WEB", workspace=workspace, network=0)
    console, _ = sign_in(EMAIL, password, now())
    console.cookies[settings.SESSION_COOKIE_NAME] = console.cookies[settings.ADMIN_SESSION_COOKIE_NAME].value
    closed = not_found_response(RequestFactory().get("/")).content
    for path in (f"/api/workspaces/northwind/projects/{web.id}/", "/api/instances/workspaces/"):
        response = console.get(path)
        assert (response.status_code, response.content) == (404, closed), path
    for path in ("audit/", "settings/ai/", "settings/email/", "settings/sign-in/"):
        assert console.get(f"/api/pz/{path}").status_code == 403, path
    assert console.get("/api/instances/configurations/").status_code == 200

    huda = make_user("huda@example.com")
    give(huda, "admin", ORG)
    reader = Client()
    reader.force_login(huda)
    for path in ("/api/pz/audience-options/", "/api/workspaces/northwind/members/"):
        response = reader.get(path)
        assert response.status_code == 200 and "mergency" not in response.content.decode(), path
    assert reader.get(f"/api/pz/people/{user.id}/").status_code == 404
    assert reader.post(f"/api/pz/people/{user.id}/deactivate/").status_code == 404


def test_it_signs_in_at_the_console_only(account):
    _, _, _, password = account
    client = Client(headers={"user-agent": "test"})
    address = client.post("/auth/sign-in/", {"email": EMAIL, "password": password})["Location"]
    assert "BOT_USER_LOGIN_FORBIDDEN" in address
    assert client.get("/api/users/me/").status_code == 401
