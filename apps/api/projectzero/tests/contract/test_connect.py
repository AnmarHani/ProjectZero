# SPDX-License-Identifier: AGPL-3.0-only

"""Programs that get their access when a person signs in and allows it: finding, asking, exchanging and ending."""

import json
from base64 import urlsafe_b64encode
from datetime import timedelta
from hashlib import sha256
from ipaddress import ip_network
from threading import Thread
from urllib.parse import parse_qsl, urlencode, urlsplit

import pytest
from django.core.cache import cache
from django.db import connection, transaction
from django.test import Client
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.org import changes, deactivation
from projectzero.org.connect import finding, giving, programs
from projectzero.org.models import ConnectCode, Program, Token, TokenSecret
from projectzero.org.tokens import service
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from projectzero.tests.net import net  # noqa: F401
from projectzero.tests.tokens import token, with_secret
from plane.db.models import Notification, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

HOST = "agent.example.net"
DESCRIBED = f"https://{HOST}/oauth/client.json"
RETURN = f"https://{HOST}/callback"
VERIFIER = "a-verifier-that-is-long-enough-for-the-standard"
CHALLENGE = urlsafe_b64encode(sha256(VERIFIER.encode()).digest()).decode().rstrip("=")
MINE = "me/tokens/"


def in_days(days):
    return (timezone.now() + timedelta(days=days)).isoformat()


def description(**changed):
    return {"client_id": DESCRIBED, "client_name": "Desk agent", "redirect_uris": [RETURN]} | changed


def question(**changed):
    """The parameters of the page. One that is None is left out."""
    values = {
        "response_type": "code",
        "client_id": DESCRIBED,
        "redirect_uri": RETURN,
        "state": "s 1&2",
        "code_challenge": CHALLENGE,
        "code_challenge_method": "S256",
        "resource": finding.issuer() + finding.RESOURCE,
    } | changed
    return "connect/?" + urlencode({key: value for key, value in values.items() if value is not None}, doseq=True)


def choice(**changed):
    return {"areas": {"work": "read"}, "places": None, "expires_at": in_days(30)} | changed


def call(user, method, path, body=None):
    """As the page does it, with the CSRF token of the session."""
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    headers = {"X-CSRFToken": client.get("/auth/get-csrf-token/").json()["csrf_token"]}
    return client.generic(method, f"/api/pz/{path}", json.dumps(body or {}), "application/json", headers=headers)


def sent_to(address):
    return dict(parse_qsl(urlsplit(address).query, keep_blank_values=True))


def code_for(user, chosen=None, **asked):
    answer = call(user, "POST", question(**asked), chosen or choice())
    assert answer.status_code == 200, answer.content
    return sent_to(answer.json()["to"])["code"]


def post(end, **form):
    body = urlencode({key: value for key, value in form.items() if value is not None}, doseq=True)
    return Client().post(f"/api/pz/connect/{end}/", body, "application/x-www-form-urlencoded")


def exchange(given, **changed):
    form = {
        "grant_type": "authorization_code",
        "code": given,
        "client_id": DESCRIBED,
        "redirect_uri": RETURN,
        "code_verifier": VERIFIER,
        "resource": finding.issuer() + finding.RESOURCE,
    }
    return post("token", **form | changed)


def renew(secret, **changed):
    return post("token", **{"grant_type": "refresh_token", "refresh_token": secret, "client_id": DESCRIBED} | changed)


def connected(user, chosen=None):
    answer = exchange(code_for(user, chosen))
    assert answer.status_code == 200, answer.content
    return answer.json()


def is_let_in(secret):
    """The middleware speaks before the view does, so this holds whatever the address for agents answers."""
    return with_secret(secret)("POST", finding.RESOURCE, {}).status_code != 401


def says(answer):
    return answer.status_code, answer.json()["error"]


@pytest.fixture(autouse=True)
def _agent(net):  # noqa: F811
    cache.clear()
    net.on(HOST, description())


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com", display_name="Sara")


@pytest.fixture
def huda(workspace, make_user):
    """An org admin."""
    user = make_user("huda@example.com", display_name="Huda")
    give(user, "admin", ORG)
    return user


@pytest.mark.parametrize("is_described", [True, False])
def test_a_program_finds_the_sign_in_asks_calls_renews_and_ends(sara, is_described):
    # It knows the address for agents and nothing else.
    refused = Client().post(finding.RESOURCE, {}, "application/json")
    assert refused.status_code == 401
    pointer = refused["WWW-Authenticate"].partition('resource_metadata="')[2].rstrip('"')
    resource = Client().get(urlsplit(pointer).path).json()
    assert resource["resource"] == finding.issuer() + "/api/mcp"
    [issuer] = resource["authorization_servers"]
    server = Client().get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == issuer

    about = {"client_name": "Desk agent", "redirect_uris": [RETURN]}
    client_id, doubt = DESCRIBED, None
    if not is_described:
        made = Client().post(urlsplit(server["registration_endpoint"]).path, about, "application/json")
        assert made.status_code == 201 and made["Cache-Control"] == "no-store"
        assert {key: made.json()[key] for key in about} == about
        client_id, doubt = made.json()["client_id"], "unproven"

    asked = question(client_id=client_id, resource=resource["resource"])
    page = call(sara, "GET", asked).json()
    assert (page["name"], page["host"], page["doubt"]) == ("Desk agent", HOST, doubt)
    assert page["home"] == (HOST if is_described else None)
    back = call(sara, "POST", asked, choice(areas={"work": "write", "docs": "read"})).json()["to"]
    assert back.startswith(RETURN + "?")
    answer = sent_to(back)
    assert (answer["state"], answer["iss"]) == ("s 1&2", issuer)

    given = exchange(answer["code"], client_id=client_id)
    assert given.status_code == 200 and given["Cache-Control"] == "no-store"
    first = given.json()
    assert (first["token_type"], first["expires_in"]) == ("Bearer", 3600)
    assert set(first["scope"].split()) == {"work.write", "docs.read"}
    assert is_let_in(first["access_token"])

    second = renew(first["refresh_token"], client_id=client_id).json()
    assert is_let_in(second["access_token"]) and second["refresh_token"] != first["refresh_token"]
    assert not is_let_in(second["refresh_token"])

    assert post("revoke", token=second["refresh_token"], client_id=client_id).status_code == 200
    assert not is_let_in(first["access_token"]) and not is_let_in(second["access_token"])
    assert says(renew(second["refresh_token"], client_id=client_id)) == (400, "invalid_grant")


@pytest.mark.parametrize(
    "address",
    [
        "https://elsewhere.example.net/callback",
        RETURN + "/",
        RETURN + "?next=1",
        RETURN.replace("https", "http"),
        RETURN.replace("https://", "https://x@"),
        "",
    ],
)
def test_nobody_is_sent_to_an_address_that_the_program_did_not_name(sara, address):
    for method in ("GET", "POST"):
        answer = call(sara, method, question(redirect_uri=address), choice())
        assert refusal(answer) == (422, "connect_wrong_return")
        assert "back" not in answer.json()["details"]
    assert not ConnectCode.objects.exists()


@pytest.mark.parametrize(
    ("changed", "error"),
    [
        ({"code_challenge": None}, "invalid_request"),
        ({"code_challenge_method": "plain"}, "invalid_request"),
        ({"code_challenge_method": None}, "invalid_request"),
        ({"code_challenge": "short"}, "invalid_request"),
        ({"response_type": "token"}, "unsupported_response_type"),
        ({"resource": "https://elsewhere.example.net/api/mcp"}, "invalid_target"),
    ],
)
def test_without_a_safe_proof_or_for_another_resource_there_is_only_a_way_back(sara, changed, error):
    answer = call(sara, "POST", question(**changed), choice())
    assert refusal(answer) == (422, "connect_not_safe")
    back = answer.json()["details"]["back"]
    assert back.startswith(RETURN + "?")
    assert sent_to(back) == {"error": error, "state": "s 1&2", "iss": finding.issuer()}
    assert not ConnectCode.objects.exists()


def test_a_parameter_that_stands_there_twice_is_refused(sara):
    answer = call(sara, "GET", question(redirect_uri=[RETURN, "https://elsewhere.example.net/"]))
    assert refusal(answer) == (422, "connect_unclear")


@pytest.mark.parametrize(
    ("changed", "error"),
    [
        ({"client_id": "https://elsewhere.example.net/oauth/client.json"}, "invalid_grant"),
        ({"client_id": None}, "invalid_grant"),
        ({"code_verifier": VERIFIER + "x"}, "invalid_grant"),
        ({"code_verifier": None}, "invalid_grant"),
        ({"redirect_uri": RETURN + "/"}, "invalid_grant"),
        ({"resource": "https://elsewhere.example.net/api/mcp"}, "invalid_target"),
        ({"code": "pz_unknown"}, "invalid_grant"),
        ({"grant_type": "password"}, "unsupported_grant_type"),
        ({"grant_type": None}, "invalid_request"),
        ({"client_id": [DESCRIBED, DESCRIBED]}, "invalid_request"),
    ],
)
def test_a_code_works_only_for_whoever_asked_for_it(sara, changed, error):
    code = code_for(sara)
    assert says(exchange(code, **changed)) == (400, error)
    assert not Token.objects.exists()
    assert exchange(code).status_code == 200


def test_a_used_code_ends_nothing_for_whoever_only_saw_it(sara):
    code = code_for(sara)
    given = exchange(code).json()
    for changed in ({"client_id": "another"}, {"redirect_uri": RETURN + "/"}, {"code_verifier": VERIFIER + "x"}):
        assert says(exchange(code, **changed)) == (400, "invalid_grant")
    assert is_let_in(given["access_token"])
    # With its proof it is the program, or somebody who has all that the program has.
    assert says(exchange(code)) == (400, "invalid_grant")
    assert not is_let_in(given["access_token"])


def test_a_code_works_for_a_minute(sara):
    code = code_for(sara)
    [kept] = ConnectCode.objects.all()
    assert timedelta(seconds=59) < kept.ends_at - timezone.now() <= timedelta(seconds=60)
    assert code not in (kept.digest, kept.address)
    ConnectCode.objects.update(ends_at=timezone.now())
    assert says(exchange(code)) == (400, "invalid_grant")
    assert not Token.objects.exists()


@pytest.mark.parametrize("what", ["code", "refresh_token"])
@pytest.mark.feature("audit")
def test_using_a_code_or_a_refresh_token_again_ends_the_connection_and_tells_the_person(sara, what):
    code = code_for(sara)
    first = exchange(code).json()
    second = renew(first["refresh_token"]).json()
    assert is_let_in(second["access_token"])
    again = exchange(code) if what == "code" else renew(first["refresh_token"])
    assert says(again) == (400, "invalid_grant")
    assert Token.objects.get().revoked_at
    assert not is_let_in(first["access_token"]) and not is_let_in(second["access_token"])
    assert says(renew(second["refresh_token"])) == (400, "invalid_grant")
    [entry] = AuditEntry.objects.filter(action="token.revoked")
    assert entry.actor_id is None and entry.before["program"] == HOST and entry.after == {"because": "used_twice"}
    assert Notification.objects.filter(receiver=sara, title__contains="Connection ended").count() == 1


def test_a_renewal_whose_answer_was_lost_can_be_repeated(sara):
    first = connected(sara)
    lost, given = (renew(first["refresh_token"]).json() for _ in range(2))
    assert is_let_in(given["access_token"]) and not is_let_in(lost["access_token"])
    assert says(renew(lost["refresh_token"])) == (400, "invalid_grant")
    assert Token.objects.get().revoked_at is None
    assert renew(given["refresh_token"]).status_code == 200
    assert not Notification.objects.filter(receiver=sara, title__contains="Connection ended").exists()


@pytest.mark.parametrize("since", ["the access token was used", "the refresh token was used", "half a minute passed"])
def test_a_renewal_cannot_be_repeated_once(sara, since):
    first = connected(sara)
    second = renew(first["refresh_token"]).json()
    if since == "the access token was used":
        assert is_let_in(second["access_token"])
    elif since == "the refresh token was used":
        assert renew(second["refresh_token"]).status_code == 200
    else:
        TokenSecret.objects.filter(renews=True).exclude(ends_at=None).update(ends_at=timezone.now() - giving.REPEATS)
    assert says(renew(first["refresh_token"])) == (400, "invalid_grant")
    assert Token.objects.get().revoked_at


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("comes_first", ["repeat", "use"])
def test_a_repeat_and_the_first_use_of_what_it_replaces_wait_for_each_other(sara, comes_first):
    first = connected(sara)
    second = renew(first["refresh_token"]).json()
    acts = {
        "repeat": lambda: renew(first["refresh_token"]).status_code == 200,
        "use": lambda: is_let_in(second["access_token"]),
    }
    worked, [comes_second] = {}, acts.keys() - {comes_first}

    def later():
        try:
            worked[comes_second] = acts[comes_second]()
        finally:
            connection.close()

    thread = Thread(target=later)
    with transaction.atomic():
        worked[comes_first] = acts[comes_first]()
        thread.start()
        thread.join(1)
        assert thread.is_alive(), "it did not wait"
    thread.join(20)
    assert worked == {comes_first: True, comes_second: False}
    assert bool(Token.objects.get().revoked_at) == (comes_first == "use")


def test_a_refresh_token_of_another_program_or_for_another_resource_is_refused_and_still_works(sara):
    given = connected(sara)
    assert says(renew(given["refresh_token"], client_id="another")) == (400, "invalid_grant")
    wrong = renew(given["refresh_token"], resource="https://elsewhere.example.net/api/mcp")
    assert says(wrong) == (400, "invalid_target")
    assert says(renew(given["access_token"])) == (400, "invalid_grant")
    assert renew(given["refresh_token"]).status_code == 200


def test_access_ends_after_an_hour_and_never_later_than_the_connection(sara):
    given = connected(sara, choice(expires_at=(timezone.now() + timedelta(minutes=10)).isoformat()))
    assert 590 < given["expires_in"] <= 600
    given = connected(sara)
    TokenSecret.objects.filter(renews=False).update(ends_at=timezone.now())
    assert not is_let_in(given["access_token"])
    later = renew(given["refresh_token"]).json()
    assert is_let_in(later["access_token"])
    # What is over goes, so that a connection does not leave a row for every hour.
    assert Token.objects.order_by("-created_at").first().secrets.filter(renews=False).count() == 1
    Token.objects.update(expires_at=timezone.now())
    assert not is_let_in(later["access_token"])
    assert says(renew(later["refresh_token"])) == (400, "invalid_grant")


def test_what_a_program_got_opens_the_address_for_agents_and_no_other(sara):
    given = connected(sara)
    answer = with_secret(given["access_token"])("GET", "projects/")
    assert refusal(answer) == (401, "token_not_accepted") and answer["WWW-Authenticate"] == "Bearer"
    refused = with_secret("pz_wrong")("POST", finding.RESOURCE, {})
    assert refused["WWW-Authenticate"].startswith('Bearer error="invalid_token", resource_metadata="')
    # A token that a person made works at both.
    assert is_let_in(token(sara)[1])


@pytest.mark.feature("audit")
def test_a_connection_is_a_row_in_the_list_of_tokens_and_can_be_changed_and_revoked_there(sara, huda):
    given = connected(sara, choice(expires_at=in_days(7)))
    [row] = caller(sara)("GET", MINE).json()["results"]
    assert (row["name"], row["program"]) == ("Desk agent", {"name": "Desk agent", "host": HOST})
    assert (row["areas"], row["places"], row["secrets"], row["state"]) == ({"work": "read"}, None, [], "live")
    assert row["last_used_at"] is None
    for action in ("token.allowed", "token.made"):
        [entry] = AuditEntry.objects.filter(action=action)
        assert (entry.actor_id, entry.target_id) == (sara.id, row["id"])
        assert entry.after["program"] == HOST and entry.after["areas"] == ["work.read"]
    assert Notification.objects.filter(receiver=sara, title__contains="New connection").count() == 1

    one = f"{MINE}{row['id']}/"
    assert caller(sara)("PATCH", one, {"areas": {"docs": "read"}}).json()["areas"] == {"docs": "read"}
    # A secret for a person to copy would be one that never changes.
    body = {"old_secret_ends": "now", "expires_at": in_days(7)}
    assert caller(sara)("POST", f"{one}rotate/", body).status_code == 404
    assert is_let_in(given["access_token"])
    assert caller(sara)("DELETE", one).status_code == 200
    assert not is_let_in(given["access_token"])
    assert says(renew(given["refresh_token"])) == (400, "invalid_grant")

    given = connected(sara)
    [row] = caller(huda)("GET", "tokens/").json()["results"]
    assert row["program"]["host"] == HOST and row["person"]["display_name"] == "Sara"
    assert caller(huda)("DELETE", f"tokens/{row['id']}/").status_code == 204
    assert not is_let_in(given["access_token"])


@pytest.mark.feature("audit")
def test_the_log_has_the_consent_with_the_address_of_the_browser_and_why_a_connection_ended(sara, huda):
    client = Client(REMOTE_ADDR="198.51.100.7")
    client.force_login(sara)
    token = client.get("/auth/get-csrf-token/").json()["csrf_token"]
    path, body = f"/api/pz/{question()}", json.dumps(choice())
    answer = client.post(path, body, "application/json", headers={"X-CSRFToken": token})
    # Before the program comes, and also if it never does.
    [entry] = AuditEntry.objects.filter(action="token.allowed")
    assert (entry.actor_id, entry.ip) == (sara.id, "198.51.100.7")

    given = exchange(sent_to(answer.json()["to"])["code"]).json()
    post("revoke", token=given["refresh_token"], client_id=DESCRIBED)
    [entry] = AuditEntry.objects.filter(action="token.revoked")
    assert (entry.actor_id, entry.after) == (None, {"because": "ended_by_program"})
    [allowed, revoked] = [
        each
        for each in reversed(caller(huda)("GET", "audit/").json()["results"])
        if each["action"] in ("token.allowed", "token.revoked")
    ]
    assert allowed["sentence"] == f"Sara allowed the app “Desk agent” ({HOST}) to work with their account."
    assert [each["value"] for each in revoked["after"]] == ["The app ended the connection itself"]


def test_the_secrets_stand_in_the_answers_alone(sara, caplog):
    code = code_for(sara)
    given = exchange(code).json()
    kept = [str(row) for model in (ConnectCode, Token, TokenSecret, AuditEntry) for row in model.objects.values()]
    kept += [caplog.text, caller(sara)("GET", MINE).content.decode()]
    for text in (code, given["access_token"], given["refresh_token"]):
        assert not any(text in place for place in kept)


def test_a_person_who_is_deactivated_loses_their_connections_and_open_codes(sara, huda):
    given, code = connected(sara), code_for(sara)
    with changes.change(huda, "test") as ch:
        deactivation.deactivate(ch, sara)
    assert not is_let_in(given["access_token"])
    assert says(renew(given["refresh_token"])) == (400, "invalid_grant")
    assert says(exchange(code)) == (400, "invalid_grant")


@pytest.mark.parametrize("off", [{"agent_sign_in": False}, {"personal_tokens": False}])
@pytest.mark.feature("audit")
def test_switched_off_nothing_can_be_connected_and_what_there_is_waits(sara, huda, off):
    given, code = connected(sara), code_for(sara)
    by_hand = token(sara)[1]
    on = {"personal_tokens": True, "longest_days": None, "agent_sign_in": True}
    admin = caller(huda)
    asked = admin("PUT", "settings/tokens/", on | off)
    assert refusal(asked) == (409, "tokens_affected")
    assert asked.json()["details"]["paused"] == (1 if "agent_sign_in" in off else 2)
    assert admin("PUT", "settings/tokens/", on | off | {"confirm": True}).json() == on | off

    assert refusal(call(sara, "GET", question())) == (403, "connect_off")
    assert refusal(call(sara, "POST", question(), choice())) == (403, "connect_off")
    assert says(exchange(code)) == (400, "invalid_grant")
    # With "invalid_grant" the program would forget what works again as soon as this is switched on.
    assert says(renew(given["refresh_token"])) == (503, "temporarily_unavailable")
    assert not is_let_in(given["access_token"])
    assert is_let_in(by_hand) == ("agent_sign_in" in off)
    for path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-authorization-server"):
        assert Client().get(path).status_code == 404
    assert Client().post(finding.RESOURCE, {}, "application/json")["WWW-Authenticate"] == "Bearer"
    register = Client().post("/api/pz/connect/register/", {"redirect_uris": [RETURN]}, "application/json")
    assert register.status_code == 404

    assert admin("PUT", "settings/tokens/", on).status_code == 200
    assert renew(given["refresh_token"]).status_code == 200
    changed = AuditEntry.objects.filter(action="token.settings_changed").earliest("at")
    assert changed.after.items() >= off.items()


def test_settings_that_say_nothing_about_agents_leave_them_as_they_are(huda):
    settings = OrgSettings.get()
    settings.agent_sign_in = False
    settings.save()
    answer = caller(huda)("PUT", "settings/tokens/", {"personal_tokens": True, "longest_days": 30})
    assert answer.json() == {"personal_tokens": True, "longest_days": 30, "agent_sign_in": False}


def test_the_longest_lifetime_holds_for_connections_and_counts_from_the_consent(sara, huda):
    given = connected(sara)
    Token.objects.update(created_at=timezone.now() - timedelta(days=5))
    renew(given["refresh_token"])
    service.save_settings(huda, on=True, days=7, confirm=True)
    left = Token.objects.get().expires_at - timezone.now()
    assert timedelta(days=1, hours=23) < left <= timedelta(days=2)
    answer = call(sara, "POST", question(), choice())
    assert refusal(answer) == (422, "token_too_long")
    assert refusal(call(sara, "POST", question(), choice(expires_at=None))) == (422, "token_too_long")


def test_the_decision_needs_the_token_of_the_session_and_a_person(sara, make_user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(sara)
    path, body = f"/api/pz/{question()}", json.dumps(choice())
    assert client.post(path, body, "application/json").status_code == 403
    origin = {"Origin": finding.issuer()}
    assert client.post(path, body, "application/json", headers=origin).status_code == 403
    assert Client().get(path).status_code in (401, 403)
    machine = make_user("machine@example.com", is_bot=True)
    assert call(machine, "POST", question(), choice()).status_code == 403
    assert not ConnectCode.objects.exists()


def test_a_connection_never_reaches_past_what_its_person_has(sara, huda, workspace):
    closed = Project.objects.create(name="Finance", identifier="FIN", network=0, workspace=workspace)
    answer = call(sara, "POST", question(), choice(places=[{"project": str(closed.id)}]))
    assert answer.status_code == 404
    for areas in ({}, {"everything": "read"}, {"audit": "write"}):
        assert call(sara, "POST", question(), choice(areas=areas)).status_code == 422
    assert refusal(call(sara, "POST", question(), choice(places=[]))) == (422, "token_without_places")
    assert not ConnectCode.objects.exists()

    grant = give(sara, "reader", {"project": closed.id})
    code = code_for(sara, choice(places=[{"project": str(closed.id)}]))
    with changes.automatic():
        grant.delete()
    assert says(exchange(code)) == (400, "invalid_grant")
    assert not Token.objects.exists()


def test_a_description_at_a_private_address_is_never_called(sara, net, settings):  # noqa: F811
    # What an admin trusts for webhooks does not hold for an address that anybody may choose.
    settings.WEBHOOK_ALLOWED_HOSTS = ["inside.example.net"]
    settings.WEBHOOK_ALLOWED_IPS = [ip_network("10.0.0.0/8"), ip_network("127.0.0.0/8")]
    net.on("inside.example.net", description(), ips=["10.0.0.7"])
    for address in ("https://inside.example.net/client.json", "https://127.0.0.1/client.json"):
        answer = call(sara, "GET", question(client_id=address))
        assert refusal(answer) == (422, "connect_unreadable")
    assert net.calls == []


@pytest.mark.parametrize(
    "said",
    [
        description(client_id=DESCRIBED + "?"),
        description(client_name="x" * 101),
        description(client_name="\u202e"),
        description(client_name=None),
        description(redirect_uris=[]),
        description(redirect_uris=["http://agent.example.net/callback"]),
        description(token_endpoint_auth_method="private_key_jwt"),
        description(padding="x" * 6000),
        (404, {}, description()),
        (302, {"Location": "https://elsewhere.example.net/"}, ""),
        "not JSON",
        [description()],
    ],
)
def test_a_description_that_is_not_as_it_must_be_connects_nobody_and_is_not_kept(sara, net, said):  # noqa: F811
    net.on("elsewhere.example.net", description())
    net.on(HOST, said, description())
    answer = call(sara, "GET", question())
    assert refusal(answer) == (422, "connect_unreadable") and answer.json()["details"] == {"host": HOST}
    assert [each.host for each in net.calls] == [HOST]
    assert call(sara, "GET", question()).status_code == 200


def test_a_description_is_read_once_and_only_for_a_person_who_opened_the_page(sara, net):  # noqa: F811
    Client().get(f"/api/pz/{question()}")
    exchange("pz_unknown")
    assert net.calls == []
    given = connected(sara)
    call(sara, "GET", question())
    renew(given["refresh_token"])
    [read] = net.calls
    assert (read.method, read.path, read.headers["accept"]) == ("GET", "/oauth/client.json", "application/json")
    assert "example.com" not in str(read.headers) and not {"referer", "cookie", "authorization"} & read.headers.keys()


def test_a_program_on_the_own_computer_returns_to_any_port_and_the_page_warns(sara, net):  # noqa: F811
    net.on(HOST, description(redirect_uris=["http://localhost/callback", "http://127.0.0.1:1/callback"]))
    for address in ("http://localhost:51234/callback", "http://127.0.0.1:8/callback"):
        assert call(sara, "GET", question(redirect_uri=address)).json()["doubt"] == "local"
    for address in ("http://localhost:51234/other", "http://[::1]:51234/callback"):
        assert refusal(call(sara, "GET", question(redirect_uri=address))) == (422, "connect_wrong_return")


def register(sender="198.51.100.7", **about):
    return Client(REMOTE_ADDR=sender).post("/api/pz/connect/register/", about, "application/json")


def test_registering_keeps_the_addresses_that_can_be_used(sara):
    local = "http://localhost:8787/callback"
    made = register(client_name="Desk\u202e agent", redirect_uris=["desk://callback", local, RETURN]).json()
    assert (made["client_name"], made["redirect_uris"]) == ("Desk agent", [local, RETURN])
    assert (made["token_endpoint_auth_method"], "client_secret" in made) == ("none", False)
    assert register(redirect_uris=[RETURN]).json()["client_name"] == HOST
    for about, error in (
        ({"client_name": "Desk agent"}, "invalid_redirect_uri"),
        ({"redirect_uris": ["desk://callback", "http://agent.example.net/"]}, "invalid_redirect_uri"),
        ({"redirect_uris": [RETURN], "client_name": "x" * 101}, "invalid_client_metadata"),
        ({"redirect_uris": [RETURN], "grant_types": ["client_credentials"]}, "invalid_client_metadata"),
    ):
        assert says(register(**about)) == (400, error)
    broken = Client().post("/api/pz/connect/register/", "{", "application/json")
    assert says(broken) == (400, "invalid_client_metadata")


def test_a_registration_without_use_is_gone_after_a_day(sara):
    unused, used = (register(redirect_uris=[RETURN]).json()["client_id"] for _ in range(2))
    assert exchange(code_for(sara, client_id=used), client_id=used).status_code == 200
    Program.objects.update(created_at=timezone.now() - programs.UNUSED)
    assert refusal(call(sara, "GET", question(client_id=unused))) == (422, "connect_unknown")
    assert call(sara, "GET", question(client_id=used)).status_code == 200
    register(redirect_uris=[RETURN])
    assert not Program.objects.filter(id=unused).exists() and Program.objects.filter(id=used).exists()


@pytest.mark.parametrize(
    ("address", "neighbour", "other"),
    [
        ("198.51.100.7", "198.51.100.7", "198.51.100.8"),
        # One home or one rented server has all addresses of such a network.
        ("2001:db8:1:2::{}", "2001:db8:1:2:ffff::1", "2001:db8:1:3::1"),
    ],
)
def test_registrations_are_limited_for_each_sender(address, neighbour, other):
    assert {register(address.format(n), redirect_uris=[RETURN]).status_code for n in range(20)} == {201}
    assert refusal(register(neighbour, redirect_uris=[RETURN])) == (429, "too_many")
    assert register(other, redirect_uris=[RETURN]).status_code == 201


def test_registrations_without_use_do_not_pile_up(sara, monkeypatch):
    monkeypatch.setattr(programs, "MOST_UNUSED", 2)
    used = register(redirect_uris=[RETURN]).json()["client_id"]
    assert exchange(code_for(sara, client_id=used), client_id=used).status_code == 200
    made = [register(redirect_uris=[RETURN]).json()["client_id"] for _ in range(3)]
    assert {str(id) for id in Program.objects.values_list("id", flat=True)} == {used, *made[1:]}


FORM, JSON = "application/x-www-form-urlencoded", "application/json"


@pytest.mark.parametrize(
    "body", ["", "[]", "null", '"x"', pytest.param("[" * 100_000, id="deep"), "\0", "=&=", "grant_type"]
)
@pytest.mark.parametrize("sort", ["", FORM, JSON, "multipart/form-data", "text/plain", "x"])
def test_whatever_a_program_sends_gets_an_answer_in_the_form_of_the_standards(body, sort):
    for end, errors in (
        ("token", {"invalid_request", "unsupported_grant_type"}),
        ("register", {"invalid_client_metadata", "invalid_redirect_uri"}),
    ):
        answer = Client().generic("POST", f"/api/pz/connect/{end}/", body, sort)
        assert answer.status_code == 400 and answer.json()["error"] in errors, answer.content
    assert Client().generic("POST", "/api/pz/connect/revoke/", body, sort).status_code in (200, 400)


def test_a_program_can_end_what_it_was_given_and_nothing_else(sara):
    given = connected(sara)
    for form in ({"token": given["refresh_token"], "client_id": "another"}, {"token": "pz_unknown"}, {}):
        assert post("revoke", **form).status_code == 200
    assert is_let_in(given["access_token"])
    assert post("revoke", token=token(sara)[1], client_id=DESCRIBED).status_code == 200
    assert Token.objects.filter(revoked_at=None).count() == 2

    assert post("revoke", token=given["access_token"], client_id=DESCRIBED).status_code == 200
    assert not is_let_in(given["access_token"])
    later = renew(given["refresh_token"]).json()
    assert post("revoke", token=later["refresh_token"], client_id=DESCRIBED).status_code == 200
    assert not is_let_in(later["access_token"])
