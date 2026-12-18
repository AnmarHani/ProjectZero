# SPDX-License-Identifier: AGPL-3.0-only

"""Joining a team by its invite link or by asking, and who decides (FR-03.13 to FR-03.16)."""

import uuid
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from django.test import Client
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.job_models import Job
from orgdesk.org import changes, departments, invitations, team_joins, teams
from orgdesk.org.models import Invitation, Provider, TeamJoin, TeamLink
from orgdesk.tests.desk import caller, refusal
from orgdesk.tests.give import ORG, give
from orgdesk.tests.unit.test_mail import configure
from plane.authentication.provider.oauth.google import GoogleOAuthProvider
from plane.celery import app
from plane.db.models import Notification, WorkspaceMemberInvite
from plane.license.models import Instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-03.13")]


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
def org(workspace, make_user):
    """Networks is a team of IT, which Mona manages; Omar leads it. Safety is a team of the organization with no lead.
    Adam is the org admin. Lina and Dana have accounts and are in no team; Eve's address is not the organization's."""
    people = {
        name: make_user(f"{name.lower()}@example.org", display_name=name)
        for name in ("Adam", "Mona", "Omar", "Lina", "Dana")
    }
    people["Eve"] = make_user("eve@elsewhere.com", display_name="Eve")
    with changes.change(workspace.owner) as ch:
        it = departments.create(ch, code="IT", name_en="IT")
        networks = teams.create(ch, name_en="Networks", department=it)
        safety = teams.create(ch, name_en="Safety")
        teams.add_member(ch, networks, people["Omar"])
        teams.set_lead(ch, networks, people["Omar"], True)
    give(people["Adam"], "org_admin", ORG)
    give(people["Mona"], "department_manager", {"department": it.id})
    return SimpleNamespace(it=it, networks=networks, safety=safety, **people)


def link_of(org, user=None, team=None):
    """Makes a link as the team's lead and gives its secret."""
    team = team or org.networks
    made = caller(user or org.Omar)("POST", f"teams/{team.id}/link/")
    assert made.status_code == 201, made.content
    return urlsplit(made.json()["url"]).path.removeprefix("/join/")


def waiting(team):
    return list(TeamJoin.objects.filter(team=team, state=TeamJoin.WAITING).values_list("user__display_name", "email"))


def members(team):
    return set(team.members.values_list("user__display_name", flat=True))


class TestTheSwitch:
    @pytest.mark.fr("FR-03.16")
    def test_on_for_a_team_of_a_department_and_off_for_one_of_the_organization(self, org):
        assert (org.networks.can_ask, org.safety.can_ask) == (True, False)
        made = caller(org.Adam)("POST", "teams/", {"name": {"en": "Fire"}})
        assert made.json()["can_ask"] is False
        made = caller(org.Mona)("POST", "teams/", {"name": {"en": "Desk"}, "department": str(org.it.id)})
        assert made.json()["can_ask"] is True

    @pytest.mark.fr("FR-03.16")
    def test_a_lead_may_switch_it_and_nothing_else(self, org):
        address = f"teams/{org.networks.id}/"
        switched = caller(org.Omar)("PATCH", address, {"can_ask": False})
        assert (switched.status_code, switched.json()["can_ask"]) == (200, False)
        assert refusal(caller(org.Omar)("PATCH", address, {"can_ask": True, "name": {"en": "x"}})) == (403, "forbidden")
        entry = AuditEntry.objects.filter(action="team.asking_switched").get()
        assert (entry.before, entry.after) == ({"can_ask": True}, {"can_ask": False})
        assert caller(org.Lina)("PATCH", address, {"can_ask": True}).status_code == 404


class TestTheLink:
    def test_is_shown_once_and_ends_after_seven_days(self, org):
        made = caller(org.Omar)("POST", f"teams/{org.networks.id}/link/")
        assert made.status_code == 201
        body = made.json()
        assert body["url"].startswith("http://localhost:3000/join/")
        assert body["domains"] == ["example.org"]
        link = TeamLink.objects.get()
        assert abs(link.expires_at - timezone.now() - timedelta(days=7)) < timedelta(minutes=1)
        secret = body["url"].rsplit("/", 1)[1]
        assert len(secret) >= 43 and secret not in str(list(TeamLink.objects.values()))
        shown = caller(org.Omar)("GET", f"teams/{org.networks.id}/link/").json()
        assert (shown["link"].keys(), shown["domains"]) == ({"expires_at", "created_at"}, ["example.org"])

    def test_a_new_one_ends_the_old_one_and_it_can_be_ended(self, org):
        first = link_of(org)
        second = link_of(org)
        assert (team_joins.link_of(first), team_joins.link_of(second).team) == (None, org.networks)
        assert caller(org.Omar)("DELETE", f"teams/{org.networks.id}/link/").status_code == 204
        assert team_joins.link_of(second) is None
        assert caller(org.Omar)("GET", f"teams/{org.networks.id}/link/").json()["link"] is None
        assert TeamLink.objects.filter(revoked_at=None).count() == 0
        assert [entry.action for entry in AuditEntry.objects.filter(action__startswith="team.link").order_by("id")] == [
            "team.link_created",
            "team.link_created",
            "team.link_ended",
        ]

    def test_an_old_one_does_not_work(self, org):
        secret = link_of(org)
        with changes.automatic():
            TeamLink.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        assert team_joins.link_of(secret) is None
        assert caller(org.Lina)("POST", "join/", {"token": secret}).status_code == 404

    @pytest.mark.parametrize(("name", "status"), [("Adam", 201), ("Mona", 201), ("Omar", 201), ("Lina", 404)])
    def test_whoever_chooses_the_members_makes_it(self, org, name, status):
        assert caller(getattr(org, name))("POST", f"teams/{org.networks.id}/link/").status_code == status

    @pytest.mark.fr("FR-03.15")
    def test_the_page_before_sign_in_never_names_the_team(self, org):
        secret = link_of(org)
        browser = Client()
        started = browser.post("/api/od/join/start/", {"token": secret}, content_type="application/json")
        assert (started.status_code, started.content) == (204, b"")
        assert browser.session[team_joins.SESSION_KEY] == secret
        wrong = browser.post("/api/od/join/start/", {"token": "nothing"}, content_type="application/json")
        assert wrong.status_code == 404
        assert "Networks" not in wrong.content.decode()
        assert Client().get("/api/od/teams/joinable/").status_code == 401


@pytest.mark.fr("FR-03.14")
class TestJoiningByTheLink:
    def test_waits_for_the_lead(self, org):
        secret = link_of(org)
        used = caller(org.Lina)("POST", "join/", {"token": secret})
        assert used.status_code == 201
        body = used.json()
        assert (body["state"], body["via"], body["team"]["name"]["label"]) == ("waiting", "link", "Networks")
        assert members(org.networks) == {"Omar"}, "nobody is in before a lead approves"
        assert caller(org.Lina)("POST", "join/", {"token": secret}).json()["id"] == body["id"], "asked once"
        assert waiting(org.networks) == [("Lina", "")]
        [notice] = Notification.objects.filter(receiver=org.Omar)
        assert notice.title == "Lina asks to join Networks"
        assert notice.data["od"]["open"] == {"type": "settings", "page": f"departments?team={org.networks.id}"}
        mine = caller(org.Lina)("GET", "me/join-requests/").json()["results"]
        assert [row["team"]["name"]["label"] for row in mine] == ["Networks"]

    def test_only_for_addresses_of_the_organization(self, org):
        refused = caller(org.Eve)("POST", "join/", {"token": link_of(org)})
        assert refusal(refused) == (403, "not_our_address")
        assert refused.json()["details"] == {"organization": "Northwind"}
        assert waiting(org.networks) == []

    def test_a_member_needs_none(self, org):
        assert refusal(caller(org.Omar)("POST", "join/", {"token": link_of(org)})) == (409, "already_member")

    def test_without_an_account_with_google(self, org, monkeypatch):
        secret = link_of(org)
        told = {"id": "g-sara", "email": "sara@example.org", "verified_email": True, "hd": "example.org"}
        told |= {"given_name": "Sara", "family_name": "Haddad"}
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_token", lambda *args, **kwargs: {"access_token": "x"})
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_response", lambda *args: told)
        browser = Client(headers={"user-agent": "test"})
        browser.post("/api/od/join/start/", {"token": secret}, content_type="application/json")
        state = parse_qs(urlsplit(browser.get("/auth/google/")["Location"]).query)["state"][0]
        answer = browser.get("/auth/google/callback/", {"code": "x", "state": state})
        query = {key: values[0] for key, values in parse_qs(urlsplit(answer["Location"]).query).items()}
        assert (query["error_code"], query["error_message"]) == ("5803", "JOIN_WAITING")
        assert browser.get("/api/users/me/").status_code == 401, "no account before the approval"
        assert waiting(org.networks) == [(None, "sara@example.org")]
        assert TeamJoin.objects.get().display_name == "Sara Haddad"

        # Approved: an invitation with the team in it, which counts although Omar manages no people.
        rows = caller(org.Omar)("GET", f"teams/{org.networks.id}/join-requests/").json()["results"]
        decided = caller(org.Omar)("POST", f"teams/{org.networks.id}/join-requests/{rows[0]['id']}/approve/")
        assert decided.json()["state"] == "approved"
        invitation = Invitation.objects.get(invite__email="sara@example.org")
        assert invitation.preset["teams"] == [str(org.networks.id)]
        assert invitations.may_register("sara@example.org", sso=True)
        queued = Job.objects.filter(kind="core.email", payload__to="sara@example.org", payload__kind="invitation")
        assert queued.exists(), "mailed to her"
        assert Notification.objects.filter(receiver=org.Adam, title="sara@example.org was invited to join a team")

        # Next time Google brings her in, and the invitation puts her in the team.
        browser = Client(headers={"user-agent": "test"})
        state = parse_qs(urlsplit(browser.get("/auth/google/")["Location"]).query)["state"][0]
        answer = browser.get("/auth/google/callback/", {"code": "x", "state": state})
        assert "error_code" not in answer["Location"], answer["Location"]
        assert members(org.networks) == {"Omar", "Sara Haddad"}

    def test_without_an_account_and_no_link_is_the_usual_refusal(self, org, monkeypatch):
        told = {"id": "g-x", "email": "x@example.org", "verified_email": True, "hd": "example.org"}
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_token", lambda *args, **kwargs: {"access_token": "x"})
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_response", lambda *args: told)
        browser = Client(headers={"user-agent": "test"})
        state = parse_qs(urlsplit(browser.get("/auth/google/")["Location"]).query)["state"][0]
        answer = browser.get("/auth/google/callback/", {"code": "x", "state": state})
        assert "SIGNUP_DISABLED" in answer["Location"]
        assert not TeamJoin.objects.exists()


@pytest.mark.fr("FR-03.16")
class TestAsking:
    def test_lists_the_teams_that_allow_it(self, org):
        rows = caller(org.Lina)("GET", "teams/joinable/").json()["results"]
        assert [(row["name"]["label"], row["asked"]) for row in rows] == [("Networks", False)]
        assert caller(org.Lina)("POST", f"teams/{org.networks.id}/join-requests/").status_code == 201
        rows = caller(org.Lina)("GET", "teams/joinable/").json()["results"]
        assert [(row["name"]["label"], row["asked"]) for row in rows] == [("Networks", True)]
        assert caller(org.Omar)("GET", "teams/joinable/").json()["results"] == [], "he is in it"

    def test_a_team_that_does_not_allow_it_looks_like_none(self, org):
        for team_id in (org.safety.id, uuid.uuid4()):
            assert caller(org.Lina)("POST", f"teams/{team_id}/join-requests/").status_code == 404
        assert not TeamJoin.objects.exists()

    @pytest.mark.fr("FR-03.10")
    def test_without_a_lead_the_managers_are_told_and_decide(self, org):
        with changes.change(org.Adam) as ch:
            teams.set_lead(ch, org.networks, org.Omar, False)
        caller(org.Lina)("POST", f"teams/{org.networks.id}/join-requests/")
        assert set(Notification.objects.values_list("receiver__display_name", flat=True)) == {"Mona"}
        join = TeamJoin.objects.get()
        address = f"teams/{org.networks.id}/join-requests/{join.id}/"
        assert refusal(caller(org.Omar)("POST", f"{address}approve/")) == (403, "forbidden"), "a member, no lead"
        assert caller(org.Mona)("POST", f"{address}approve/").status_code == 200
        assert members(org.networks) == {"Omar", "Lina"}


@pytest.mark.fr("FR-03.14")
class TestDeciding:
    @pytest.fixture
    def asked(self, org):
        caller(org.Lina)("POST", f"teams/{org.networks.id}/join-requests/")
        return f"teams/{org.networks.id}/join-requests/{TeamJoin.objects.get().id}/"

    def test_approving_adds_the_person(self, org, asked):
        approved = caller(org.Omar)("POST", f"{asked}approve/")
        assert (approved.status_code, approved.json()["state"]) == (200, "approved")
        assert members(org.networks) == {"Omar", "Lina"}
        join = TeamJoin.objects.get()
        assert (join.decided_by, join.decided_at is not None) == (org.Omar, True)
        assert AuditEntry.objects.filter(action="team.join_approved", target_id=org.networks.id).exists()
        assert refusal(caller(org.Omar)("POST", f"{asked}decline/")) == (409, "already_decided")

    def test_declining_adds_nobody(self, org, asked):
        assert caller(org.Omar)("POST", f"{asked}decline/").json()["state"] == "declined"
        assert members(org.networks) == {"Omar"}
        assert caller(org.Omar)("GET", f"teams/{org.networks.id}/join-requests/").json()["results"] == []
        assert caller(org.Lina)("POST", f"teams/{org.networks.id}/join-requests/").status_code == 201, "may ask again"

    def test_only_whoever_chooses_the_members(self, org, asked):
        for name in ("Lina", "Dana"):
            assert caller(getattr(org, name))("POST", f"{asked}approve/").status_code == 404
            assert caller(getattr(org, name))("GET", f"teams/{org.networks.id}/join-requests/").status_code == 404
        other = f"teams/{org.safety.id}/join-requests/{TeamJoin.objects.get().id}/approve/"
        assert caller(org.Adam)("POST", other).status_code == 404, "the request belongs to another team"
        assert members(org.networks) == {"Omar"}

    def test_the_list_shows_who_asked(self, org, asked):
        [row] = caller(org.Omar)("GET", f"teams/{org.networks.id}/join-requests/").json()["results"]
        assert (row["person"]["display_name"], row["via"], row["state"]) == ("Lina", "ask", "waiting")
        assert WorkspaceMemberInvite.objects.count() == 0
