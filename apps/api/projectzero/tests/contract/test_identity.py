# SPDX-License-Identifier: AGPL-3.0-only

from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from django.test import Client
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, identity, invitations
from projectzero.org.identity import resolve_user
from projectzero.org.models import Provider
from projectzero.tests.give import ORG, give
from projectzero.tests.unit.test_mail import configure
from plane.authentication.adapter import oauth
from plane.authentication.adapter.error import AuthenticationException
from plane.authentication.provider.oauth.google import GoogleOAuthProvider
from plane.celery import app
from plane.db.models import Account, Notification, User
from plane.license.models import Instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("sign_in")]

SARA = "sara@example.org"
PASSWORD = "Correct-Horse-7-Battery"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace):
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("plane.authentication.rate_limit.authentication_throttle_allows", lambda request: True)
    Provider.objects.create(provider="google", allowed_domains=["example.org"])
    configure(IS_GOOGLE_ENABLED="1", GOOGLE_CLIENT_ID="id", GOOGLE_CLIENT_SECRET="x")
    Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now(), is_setup_done=True
    )


@pytest.fixture
def huda(make_user):
    person = make_user("huda@example.org", display_name="Huda")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def sara(make_user):
    """Has an account and never used Google."""
    return make_user(SARA, display_name="Sara")


@pytest.fixture
def google(monkeypatch):
    """Signs in with a Google account and gives the browser and the parameters of the page it lands on."""

    def sign_in(id="google-1", email=SARA, hd="example.org", **told):
        told = {"id": id, "email": email, "verified_email": True, **({"hd": hd} if hd else {}), **told}
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_token", lambda *args, **kwargs: {"access_token": "x"})
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_response", lambda *args: told)
        client = Client(headers={"user-agent": "test"})
        state = parse_qs(urlsplit(client.get("/auth/google/")["Location"]).query)["state"][0]
        answer = client.get("/auth/google/callback/", {"code": "x", "state": state})
        return client, {key: values[0] for key, values in parse_qs(urlsplit(answer["Location"]).query).items()}

    return sign_in


def account_of(outcome):
    """The account that the browser is signed in to."""
    client, told = outcome
    assert "error_code" not in told, told
    return client.get("/api/users/me/").json()["email"]


def refusal(outcome):
    client, told = outcome
    assert client.get("/api/users/me/").status_code == 401
    return told["error_message"]


def test_the_first_sign_in_links_the_account_and_the_next_ones_go_by_the_id(huda, google):
    with changes.change(huda) as ch:
        invitations.invite(ch, SARA, {})
    assert account_of(google()) == SARA
    account = Account.objects.get()
    assert (account.provider, account.provider_account_id, account.user.email) == ("google", "google-1", SARA)

    assert account_of(google(email="sara.haddad@example.org")) == SARA, "Google has a new address for her"
    assert User.objects.filter(email__startswith="sara").count() == Account.objects.count() == 1


def test_an_address_that_another_person_has_now_does_not_open_the_account_of_its_first_owner(google, make_user):
    """Sara's address at Google was changed, and the new one is that of an account here that is not hers."""
    make_user("omar@example.org")
    make_user(SARA)
    assert account_of(google()) == SARA
    assert account_of(google(email="omar@example.org")) == SARA


@pytest.mark.parametrize("is_active", [True, False])
def test_a_reused_address_is_refused_and_the_org_admins_are_told(huda, sara, google, make_user, is_active):
    omar = make_user("omar@example.org")
    assert account_of(google()) == SARA
    User.objects.filter(id=sara.id).update(is_active=is_active)

    client, told = google(id="google-2")
    assert refusal((client, told)) == "IDENTITY_REUSED"
    assert told["error_code"] == "5801"
    assert Account.objects.get().provider_account_id == "google-1"

    notice = Notification.objects.get()
    assert (notice.receiver, notice.title) == (huda, i18n.t("people.identity_reused_title", "en", email=SARA))
    assert not Notification.objects.filter(receiver=omar).exists()
    entry = AuditEntry.objects.get(action="signin.refused_identity_reused")
    assert (entry.target_id, entry.after) == (str(sara.id), {"provider": "google", "domain": "example.org"})
    assert "google-" not in str([notice.data, entry.after, entry.before])


@pytest.mark.feature("sign_in")
@pytest.mark.parametrize(
    ("email", "hd"),
    [
        ("sara@gmail.com", None),
        ("sara@example.net", "example.net"),
        (SARA, "example.net"),
        ("sara@example.net", "example.org"),
        ("sara@sub.example.org", "example.org"),
        ("sara@example.org.evil.net", "example.org.evil.net"),
        # Anybody can open a Google account of their own with a work address.
        (SARA, None),
        (SARA, ""),
    ],
)
def test_only_accounts_of_the_organization_come_in(sara, google, email, hd):
    client, told = google(email=email, hd=hd)
    assert refusal((client, told)) == "DOMAIN_NOT_ALLOWED"
    assert (told["error_code"], told["domain"]) == ("5802", "example.org")
    assert not Account.objects.exists()
    entry = AuditEntry.objects.get(action="signin.refused_domain")
    assert entry.after == {"provider": "google", "domain": email.partition("@")[2]}


@pytest.mark.feature("sign_in")
def test_a_linked_account_that_left_the_organizations_google_is_refused_too(sara, google):
    assert account_of(google(hd="Example.org")) == SARA
    assert refusal(google(hd=None)) == "DOMAIN_NOT_ALLOWED"
    assert refusal(google(hd="example.net")) == "DOMAIN_NOT_ALLOWED"


@pytest.mark.feature("sign_in")
def test_nobody_comes_in_with_google_while_no_domain_is_approved(sara, google):
    Provider.objects.update(allowed_domains=[])
    assert refusal(google()) == refusal(google(hd=None)) == "DOMAIN_NOT_ALLOWED"


@pytest.mark.feature("sign_in")
@pytest.mark.parametrize("verified", [False, None, "true"])
def test_an_address_that_google_has_not_verified_is_refused(sara, google, verified):
    assert refusal(google(verified_email=verified)) == "OAUTH_PROVIDER_UNVERIFIED_EMAIL"
    with pytest.raises(AuthenticationException) as refused:
        resolve_user("google", "google-1", SARA, False, "example.org")
    assert refused.value.error_message == "OAUTH_PROVIDER_UNVERIFIED_EMAIL"
    assert not Account.objects.exists()


@pytest.mark.parametrize("id", [None, ""])
def test_without_a_permanent_id_nobody_is_found(sara, google, id):
    assert refusal(google(id=id)) == "OAUTH_NOT_CONFIGURED"


@pytest.mark.feature("sign_in")
def test_a_second_provider_with_the_same_address_opens_nothing(sara, google):
    """Nobody approved a domain for it, so its word is worth nothing, also for an account it was once linked to."""
    assert account_of(google()) == SARA
    Account.objects.create(user=sara, provider="github", provider_account_id="github-2")
    for id in ("google-1", "github-1", "github-2"):
        for hd in ("example.org", None):
            with pytest.raises(AuthenticationException) as refused:
                resolve_user("github", id, SARA, True, hd)
            assert refused.value.error_message == "DOMAIN_NOT_ALLOWED"


@pytest.mark.parametrize("last_logout_time", [None, timezone.now()])
def test_a_deactivated_person_does_not_come_back(sara, google, last_logout_time):
    """Plane would activate the account of somebody who never signed out."""
    sara.set_password(PASSWORD)
    sara.save()
    assert account_of(google()) == SARA
    User.objects.filter(id=sara.id).update(is_active=False, last_logout_time=last_logout_time)
    assert refusal(google()) == refusal(password()) == "USER_ACCOUNT_DEACTIVATED"
    Account.objects.all().delete()
    assert refusal(google()) == "USER_ACCOUNT_DEACTIVATED"
    assert not User.objects.get(id=sara.id).is_active


def password(email=SARA, given=PASSWORD):
    client = Client(headers={"user-agent": "test"})
    answer = client.post("/auth/sign-in/", {"email": email, "password": given})
    return client, {key: values[0] for key, values in parse_qs(urlsplit(answer["Location"]).query).items()}


def test_a_password_still_works_also_beside_google(sara, google):
    sara.set_password(PASSWORD)
    sara.save()
    assert account_of(password()) == SARA
    assert refusal(password(given="wrong")) == "AUTHENTICATION_FAILED_SIGN_IN"
    assert account_of(google()) == SARA
    assert account_of(password()) == SARA
    assert account_of(password(email="Sara@Example.org")) == SARA


def test_a_provider_that_does_not_answer_holds_no_request(monkeypatch, rf):
    waited = []

    def silent(*args, timeout=None, **kwargs):
        waited.append(timeout)
        raise requests.Timeout

    monkeypatch.setattr(requests, "post", silent)
    monkeypatch.setattr(requests, "get", silent)
    provider = GoogleOAuthProvider(rf.get("/"), code="x")
    provider.token_data = {}
    for ask in (lambda: provider.get_user_token({}), provider.get_user_response):
        with pytest.raises(AuthenticationException):
            ask()
    assert waited == [oauth.TIMEOUT] * 2


def test_our_codes_are_none_of_planes():
    assert len(set(identity.CODES.values())) == len(identity.CODES)
