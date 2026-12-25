# SPDX-License-Identifier: AGPL-3.0-only

import json
import logging
import smtplib
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.mail_models import Email
from projectzero.core.models import OrgSettings
from projectzero.org import access, changes, invitations, people, projector, roles
from projectzero.org.gate.disabled import DISABLED
from projectzero.org.models import Department, Invitation, Person, Provider, Team
from projectzero.tests.give import ORG, give, take
from projectzero.tests.unit.test_mail import Relay, configure, run_jobs_now
from plane.authentication.provider.oauth.google import GoogleOAuthProvider
from plane.authentication.utils.redirection_path import get_redirection_path
from plane.celery import app
from plane.db.models import Profile, Project, ProjectMember, User, WorkspaceMember, WorkspaceMemberInvite
from plane.license.models import Instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

URL = "/api/workspaces/northwind/invitations/"
SARA = "sara@example.com"
PASSWORD = "Correct-Horse-7-Battery"
REFUSED = "SIGNUP_DISABLED"
# Where the browser goes after a sign-in. That page opens the last workspace.
HOME = "http://localhost:3000"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace):
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("plane.authentication.rate_limit.authentication_throttle_allows", lambda request: True)
    Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now(), is_setup_done=True
    )


class Caller:
    def __init__(self, user):
        self.user, self.client = user, Client()
        self.client.force_login(user)

    def __call__(self, method, url=URL, body=None):
        return self.client.generic(method, url, json.dumps(body or {}), content_type="application/json")

    def invite(self, email=SARA, **preset):
        """Returns the link."""
        response = self("POST", body={"emails": [{"email": email, "role": 20}], **preset})
        assert response.status_code == 201, response.content
        return response.json()[0]["link"]

    def upload(self, text, query="", name="people.csv"):
        content = text if isinstance(text, bytes) else text.encode()
        return self.client.post(URL + query, {"file": SimpleUploadedFile(name, content, "text/csv")})


@pytest.fixture
def person(make_user):
    def make(name, *given):
        """`given` is a role and a place."""
        user = make_user(f"{name}@example.com", display_name=name)
        give(user, *(given or ([], ORG)))
        return Caller(user)

    return make


@pytest.fixture
def admin(person):
    return person("huda", "admin", ORG)


@pytest.fixture
def recruiter(person):
    """May manage people, and nothing else."""
    return person("rami", ["org.people.manage"], ORG)


@pytest.fixture
def web(workspace):
    return Project.objects.create(
        name="Website", identifier="WEB", workspace=workspace, network=0, guest_view_all_features=True
    )


@pytest.fixture
def unit(db):
    with changes.automatic():
        return Team.objects.create(name_en="Approvers", name_ar="المعتمِدون")


@pytest.fixture
def it(db):
    with changes.automatic():
        return Department.objects.create(code="IT", name_en="IT support", name_ar="الدعم التقني")


@pytest.fixture
def preset(admin, unit, it, web):
    return {
        "manager": str(admin.user.id),
        "teams": [str(unit.id)],
        "departments": [str(it.id)],
        "grants": [{"role": str(roles.builtin("reader").id), "place": {"project": str(web.id)}}],
        "locale": "ar",
    }


def browser():
    return Client(headers={"user-agent": "test"})


def secret_of(link):
    return urlsplit(link).fragment.removeprefix("invitation=")


def register(link="", email=SARA, name=""):
    """What the sign-up form sends. Returns where the browser is sent."""
    form = {"email": email, "password": PASSWORD, "name": name}
    if link:
        form["invitation"] = secret_of(link)
    response = browser().post("/auth/sign-up/", form)
    assert response.status_code == 302
    return response["Location"]


def sign_in(email=SARA):
    return browser().post("/auth/sign-in/", {"email": email, "password": PASSWORD})["Location"]


@pytest.fixture
def google(monkeypatch):
    """`google("sara@example.com")`: comes back from Google with this address. Returns where the browser is sent."""
    configure(IS_GOOGLE_ENABLED="1", GOOGLE_CLIENT_ID="id", GOOGLE_CLIENT_SECRET="x")
    Provider.objects.create(provider="google", allowed_domains=["example.com", "example.org"])

    def come_back(email, verified=True):
        told = {"email": email, "verified_email": verified, "id": email.lower(), "hd": "example.com"}
        told["given_name"] = "Sara"
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_token", lambda *args, **kwargs: {"access_token": "x"})
        monkeypatch.setattr(GoogleOAuthProvider, "get_user_response", lambda *args: told)
        client = browser()
        state = parse_qs(urlsplit(client.get("/auth/google/")["Location"]).query)["state"][0]
        return client.get("/auth/google/callback/", {"code": "x", "state": state})["Location"]

    return come_back


def lapse():
    with changes.automatic():
        Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))


@pytest.mark.feature("people")
class TestInviting:
    def test_the_link_is_answered_once(self, admin):
        response = admin("POST", body={"emails": [{"email": " Sara@Example.com", "role": 20}]})
        assert response.status_code == 201
        [made] = response.json()
        assert made.keys() == {"id", "email", "expires_at", "link"}
        assert made["email"] == SARA
        assert made["link"].startswith("http://localhost:3000/sign-up/?email=sara%40example.com#invitation=")
        assert len(secret_of(made["link"])) >= 43

        [row] = admin("GET").json()
        assert (row["id"], row["email"], row["role"]) == (made["id"], SARA, 15)
        assert row["pz"] == {"expires_at": made["expires_at"], "expired": False}
        assert row["created_by"] == str(admin.user.id)
        assert not {"token", "invite_link", "link"} & row.keys()
        assert secret_of(made["link"]) not in json.dumps(row)

    @pytest.mark.feature("access")
    def test_needs_the_permission(self, person, admin):
        admin.invite()
        row = WorkspaceMemberInvite.objects.get()
        sara = person("omar")
        for method, url in (("GET", URL), ("POST", URL), ("DELETE", f"{URL}{row.id}/")):
            response = sara(method, url, {"emails": [{"email": "x@example.com"}]})
            assert (response.status_code, response.json()["code"]) == (403, "forbidden")
            assert SARA not in response.content.decode()
            assert Client().generic(method, url).status_code == 401
        assert WorkspaceMemberInvite.objects.count() == 1

    def test_planes_other_methods_are_closed(self, admin):
        admin.invite()
        url = f"{URL}{WorkspaceMemberInvite.objects.get().id}/"
        for method in ("GET", "PATCH", "PUT"):
            assert admin(method, url, {"role": 20}).status_code == 404
        closed = {route for routes in DISABLED.values() for route in routes}
        assert {
            "api/workspaces/<str:slug>/invitations/<uuid:pk>/join/",
            "api/users/me/workspaces/invitations/",
        } <= closed
        assert admin("POST", f"{url}join/", {"token": "x", "accepted": True}).status_code == 404

    def test_who_has_an_account_is_not_invited(self, admin, person):
        omar = person("omar").user
        User.objects.filter(id=omar.id).update(is_active=False)
        response = admin("POST", body={"emails": [{"email": SARA}, {"email": omar.email}]})
        assert (response.status_code, response.json()["code"]) == (409, "has_account")
        assert omar.email in response.json()["message"]
        assert not WorkspaceMemberInvite.objects.exists() and not Job.objects.exists()

    def test_what_is_wrong_in_the_body_is_named(self, admin, preset):
        gone = str(uuid.uuid4())
        for wrong in ({"manager": gone}, {"teams": [gone]}, {"departments": [gone]}, {"locale": "fr"}, {"grants": 1}):
            response = admin("POST", body={"emails": [{"email": SARA}], **wrong})
            assert (response.status_code, list(response.json()["details"]["fields"])) == (422, list(wrong))
        for emails in ([], [{"email": "sara"}], [{"role": 15}], "sara@example.com"):
            assert admin("POST", body={"emails": emails}).status_code == 422
        manager = str(roles.builtin("manager").id)
        for place, role, status in (({"project": gone}, None, 404), (ORG, manager, 422)):
            grant = {**preset["grants"][0], "place": place} | ({"role": role} if role else {})
            assert admin("POST", body={"emails": [{"email": SARA}], "grants": [grant]}).status_code == status
        assert not WorkspaceMemberInvite.objects.exists()

    @pytest.mark.feature("access")
    def test_nobody_presets_more_than_they_may_give(self, recruiter, preset, unit, it, web, person):
        """The recruiter decides about no role, and the team and the department bring access they do not have."""
        give([{"kind": "team", "id": unit.id}], "reader", {"project": web.id})
        give([{"kind": "department", "id": it.id}], "resolver", {"department": it.id})
        for kind, code in {
            "grants": "forbidden",
            "teams": "confers_more_than_you_hold",
            "departments": "confers_more_than_you_hold",
        }.items():
            response = recruiter("POST", body={"emails": [{"email": SARA}], kind: preset[kind]})
            assert (response.status_code, response.json()["code"]) == (403, code)

        # Deciding about a project is not enough to give more than one holds there.
        lina = person("lina", ["org.people.manage"], ORG)
        give(lina.user, ["project.read", "type.requests.read", "project.access.grant"], {"project": web.id})
        grant = {"role": str(roles.builtin("manager").id), "place": {"project": str(web.id)}}
        response = lina("POST", body={"emails": [{"email": SARA}], "grants": [grant]})
        assert (response.status_code, response.json()["code"]) == (403, "cannot_grant_more_than_you_hold")
        assert not WorkspaceMemberInvite.objects.exists()
        assert lina.invite(grants=preset["grants"], teams=preset["teams"])


@pytest.mark.feature("people")
class TestFirstSignIn:
    def test_gives_all_that_was_preset(self, admin, preset, unit, it, web):
        link = admin.invite(**preset)
        assert register(link) == HOME

        sara = User.objects.get(email=SARA)
        assert Person.objects.get(user=sara).manager == admin.user
        assert unit.members.filter(user=sara).exists() and it.members.filter(user=sara).exists()
        assert access.tier(sara.id, web.id) == 5
        assert ProjectMember.objects.get(project=web, member=sara).role == 5
        assert WorkspaceMember.objects.get(member=sara).role == 15

        assert get_redirection_path(sara) == "northwind", "not Plane's first steps"
        profile = Profile.objects.get(user=sara)
        assert (profile.is_onboarded, profile.last_workspace_id) == (False, web.workspace_id), "our four screens wait"
        assert profile.language == "ar"
        row = WorkspaceMemberInvite.objects.get()
        assert row.accepted and row.responded_at
        assert admin("GET").json() == []

        for action in ("person.manager_changed", "team.member_added", "department.member_added", "grant.created"):
            entry = AuditEntry.objects.get(action=action)
            assert (entry.actor_id, entry.reason) == (admin.user.id, "invitation")
        accepted = AuditEntry.objects.get(action="invitation.accepted")
        assert accepted.after == {"user_id": str(sara.id), "left_out": []}

    def test_without_a_preset_they_have_nothing_but_the_workspace(self, admin):
        admin("PATCH", "/api/pz/settings/organization/", {"default_locale": "ar"})
        register(admin.invite())
        sara = User.objects.get(email=SARA)
        assert WorkspaceMember.objects.get(member=sara).role == 15
        nothing = {"organization": set(), "departments": {}, "folders": {}, "projects": {}, "types": {}}
        assert access.everything(sara.id) == nothing

    def test_with_google(self, admin, preset, google, unit):
        admin.invite(**preset)
        assert google(SARA) == HOME
        assert unit.members.filter(user__email=SARA).exists()
        assert google(SARA) == HOME, "the second time needs no invitation"
        assert User.objects.filter(email=SARA).count() == 1

    @pytest.mark.parametrize(
        ("typed", "names"),
        [
            ("  Sara  Al   Harbi ", ("Sara", "Al Harbi", "Sara Al Harbi")),
            ("Sara", ("Sara", "", "Sara")),
            ("", ("", "", "sara")),
            ("Win at https://example.org", ("", "", "sara")),
            ("س" * 400, ("س" * 150, "", "س" * 150)),
        ],
    )
    def test_the_name_comes_from_the_form(self, admin, typed, names):
        assert register(admin.invite(), name=typed) == HOME
        sara = User.objects.get(email=SARA)
        assert (sara.first_name, sara.last_name, sara.display_name) == names

    @pytest.mark.feature("personal_tasks")
    @pytest.mark.parametrize("method", ["form", "google"])
    def test_their_times_are_the_organizations(self, admin, google, method):
        """Whichever way they come in first."""
        settings = OrgSettings.get()
        settings.timezone = "Asia/Riyadh"
        settings.save()
        link = admin.invite()
        register(link) if method == "form" else google(SARA)
        assert User.objects.get(email=SARA).user_timezone == "Asia/Riyadh"

    def test_the_name_comes_from_google(self, admin, google):
        admin.invite()
        google(SARA)
        assert User.objects.get(email=SARA).display_name == "Sara"
        User.objects.update(display_name="Sara H.")
        google(SARA)
        assert User.objects.get(email=SARA).display_name == "Sara H.", "only the first time"

    def test_what_the_inviter_may_no_longer_give_is_left_out(self, person, preset, unit, it, web):
        """They still manage people. Nothing else of what they may do is left, and one team is gone."""
        rami = person("rami", ["org.people.manage"], ORG)
        taken = give(rami.user, "manager", {"project": web.id})
        with changes.automatic():
            gone = Team.objects.create(name_en="Gone")
        link = rami.invite(**{**preset, "teams": [str(unit.id), str(gone.id)]})
        give([{"kind": "team", "id": unit.id}], "admin", ORG)
        take(taken)
        with changes.automatic():
            Team.objects.filter(id=gone.id).delete()

        assert register(link) == HOME
        sara = User.objects.get(email=SARA)
        assert it.members.filter(user=sara).exists(), "this one they may still give"
        assert not unit.members.filter(user=sara).exists() and not access.tier(sara.id, web.id)
        left_out = AuditEntry.objects.get(action="invitation.accepted").after["left_out"]
        assert left_out == [str(unit.id), str(gone.id), *preset["grants"]]

    def test_a_sign_in_finishes_what_the_first_one_could_not(self, admin, preset, unit, monkeypatch):
        link, add = admin.invite(**preset), people.set_manager
        monkeypatch.setattr(people, "set_manager", lambda *args: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            register(link)
        assert User.objects.filter(email=SARA).exists() and not unit.members.exists(), "all of it or nothing"
        monkeypatch.setattr(people, "set_manager", add)
        assert sign_in() == HOME
        assert unit.members.filter(user__email=SARA).exists()

    def test_the_four_first_screens_come_once(self, admin, client):
        register(admin.invite())
        sara = User.objects.get(email=SARA)
        client.force_login(sara)
        assert client.patch("/api/users/me/onboard/", {"is_onboarded": True}, "application/json").status_code == 200
        assert sign_in() == HOME
        assert Profile.objects.get(user=sara).is_onboarded

    def test_an_old_account_never_sees_planes_first_steps(self, make_user, workspace):
        """And an old invitation that Plane made, with a role that nobody may have, does not stop the sign-in."""
        omar = make_user("omar@example.com")
        omar.set_password(PASSWORD)
        omar.save()
        projector.project([omar.id])
        WorkspaceMemberInvite.objects.create(
            workspace=workspace, email=omar.email, role=20, accepted=True, token="x", created_by=omar
        )
        assert sign_in(omar.email) == HOME
        assert get_redirection_path(omar) == "northwind"
        profile = Profile.objects.get(user=omar)
        assert (profile.last_workspace_id, profile.language) == (workspace.id, "en")
        assert WorkspaceMember.objects.get(member=omar).role == 15


@pytest.mark.feature("people")
class TestWhoMayRegister:
    def test_every_refusal_says_the_same(self, admin, recruiter, workspace, monkeypatch, google):
        never = register("#invitation=guess")
        assert REFUSED in never and "guess" not in never
        assert never == register() == google(SARA)

        link = admin.invite()
        assert register() == register("#invitation=guess") == register(link + "x") == never
        lapse()
        assert register(link) == google(SARA) == never

        admin("DELETE", f"{URL}{WorkspaceMemberInvite.objects.get().id}/")
        assert register(admin.invite("omar@example.com")) == never, "the secret of somebody else"
        WorkspaceMemberInvite.objects.create(workspace=workspace, email=SARA, token="planes", role=20, accepted=True)
        assert register("#invitation=planes") == google(SARA) == never, "an invitation that Plane made"
        assert not User.objects.filter(email=SARA).exists()

    @pytest.mark.feature("people")
    def test_a_cancelled_invitation_is_gone(self, admin):
        link = admin.invite()
        assert admin("DELETE", f"{URL}{WorkspaceMemberInvite.objects.get().id}/").status_code == 204
        assert REFUSED in register(link)
        assert not WorkspaceMemberInvite.all_objects.exists() and not Invitation.objects.exists()
        assert admin("DELETE", f"{URL}{uuid.uuid4()}/").status_code == 404
        run_jobs_now()
        assert not Email.objects.exists(), "the email that was still waiting"

    @pytest.mark.feature("people")
    def test_inviting_again_renews(self, admin, recruiter, preset, unit, settings):
        settings.PZ_INVITATION_DAYS = 3
        old = admin.invite(**preset)
        lapse()
        assert admin("GET").json()[0]["pz"]["expired"] is True
        new = admin.invite(teams=[])
        [row] = admin("GET").json()
        assert row["pz"]["expired"] is False
        days = Invitation.objects.get().expires_at - timezone.now()
        assert timedelta(days=2.9) < days < timedelta(days=3)

        assert REFUSED in register(old)
        register(new)
        sara = User.objects.get(email=SARA)
        assert sara.pz_person.manager == admin.user, "what the second one leaves out stays"
        assert not unit.members.exists()

    def test_who_renews_must_be_able_to_give_it_all(self, admin, recruiter, preset):
        admin.invite(**preset)
        assert recruiter("POST", body={"emails": [{"email": SARA}]}).json()["code"] == "forbidden"
        assert recruiter.invite(grants=[])
        assert Invitation.objects.get().invited_by == recruiter.user

    def test_an_invitation_ends_with_the_right_of_its_inviter(self, person, admin, google):
        """Somebody who was sent away must not come back through an invitation to their private address."""
        rami = person("rami", ["org.people.manage"], ORG)
        link = rami.invite()
        User.objects.filter(id=rami.user.id).update(is_active=False)
        assert admin("GET").json()[0]["pz"]["expired"] is True
        assert REFUSED in register(link) and REFUSED in google(SARA)
        run_jobs_now()
        assert not Email.objects.exists()
        assert register(admin.invite()) == HOME

    def test_the_secret_works_once(self, admin):
        link = admin.invite()
        register(link)
        User.objects.filter(email=SARA).update(email="moved@example.com")
        assert REFUSED in register(link)

    def test_single_sign_on_needs_exactly_this_verified_address(self, admin, google):
        admin.invite()
        for email in ("sara@example.org", "sara+x@example.com", "sarah@example.com"):
            assert REFUSED in google(email)
        assert "OAUTH_PROVIDER_UNVERIFIED_EMAIL" in google(SARA, verified=False)
        assert not User.objects.filter(email=SARA).exists()
        assert google("Sara@Example.com") == HOME

    def test_the_secret_is_compared_in_constant_time(self, admin, monkeypatch):
        link, compared = admin.invite(), []
        monkeypatch.setattr(invitations, "constant_time_compare", lambda *pair: compared.append(pair) or True)
        assert invitations.may_register(SARA, secret_of(link))
        assert len(compared) == 2
        assert invitations.may_register("nobody@example.com", "x")
        assert len(compared) == 4, "as much work for an address that was never invited"


class QuotingRelay(Relay):
    """Refuses each email and repeats the link in it, which it does not like."""

    def sendmail(self, *email):
        super().sendmail(*email)
        raise smtplib.SMTPDataError(550, f"blocked: {mailed(self)}".encode())


def mailed(relay):
    """The link in the last email."""
    text = relay.sent[-1][2].get_body(("plain",)).get_content()
    return next(word for word in text.split() if word.startswith("http"))


class TestSecret:
    @pytest.fixture
    def relay(self, monkeypatch, settings):
        settings.EMAIL_BACKEND = "projectzero.core.mail.backend.EmailBackend"
        relay = Relay()
        monkeypatch.setattr(smtplib, "SMTP", relay)
        configure(EMAIL_HOST="relay.example.com", EMAIL_FROM="desk@example.com")
        return relay

    def test_is_stored_and_logged_nowhere(self, admin, relay, preset, monkeypatch, caplog):
        for name in list(logging.root.manager.loggerDict):
            monkeypatch.setattr(logging.getLogger(name), "propagate", True)
            monkeypatch.setattr(logging.getLogger(name), "disabled", False)
        caplog.set_level(logging.INFO)
        links = []

        def nowhere():
            kept = "".join(str(list(model._base_manager.values())) for model in apps.get_models())
            assert SARA in kept and "/auth/sign-up/" in caplog.text, "this would find it"
            for text in (*map(secret_of, links), "invitation=", "/sign-up/?"):
                assert text not in kept and text not in caplog.text

        register()
        links.append(admin.invite(**preset))
        nowhere()

        quoting = QuotingRelay()
        with monkeypatch.context() as patch:
            patch.setattr(smtplib, "SMTP", quoting)
            run_jobs_now()
        assert Email.objects.get().last_error_raw.endswith("blocked: …")
        links.append(mailed(quoting))
        nowhere()

        run_jobs_now()
        assert Email.objects.get().state == "sent"
        links.append(mailed(relay))
        assert len(set(links)) == 3
        assert REFUSED in register(links[1]), "the one of an earlier attempt"
        assert register(links[2]) == HOME
        nowhere()

    def test_the_link_of_the_inviter_works_beside_the_email(self, admin, relay):
        """Without a relay, or before the email arrives, the inviter sends the link themselves."""
        shown = admin.invite()
        relay.refuse["connect"] = ConnectionRefusedError()
        run_jobs_now()
        relay.refuse.clear()
        run_jobs_now()
        assert secret_of(mailed(relay)) != secret_of(shown)
        assert relay.sent[0][2]["Subject"] == "You are invited to ProjectZero"
        assert register(shown) == HOME

    def test_a_job_that_runs_twice_leaves_the_link_alone(self, admin, relay):
        admin.invite()
        run_jobs_now()
        Job.objects.update(state="queued")
        jobs.run_due()
        assert len(relay.sent) == 1
        assert register(mailed(relay)) == HOME

    def test_an_email_for_an_older_invitation_is_not_sent(self, admin, relay):
        admin.invite(locale="ar")
        admin.invite()
        run_jobs_now()
        assert len(relay.sent) == 1
        assert relay.sent[0][2]["Subject"] == "لديك دعوة إلى ProjectZero"

    def test_the_log_says_who_invited_whom_to_what(self, admin, preset):
        admin.invite(**preset)
        [row] = admin("GET").json()
        entry = AuditEntry.objects.get(action="person.invited")
        assert (entry.actor_id, entry.target_id) == (admin.user.id, row["id"])
        del preset["locale"]
        assert entry.after.pop("expires_at")[:19] == row["pz"]["expires_at"][:19]
        assert entry.after == preset
        admin("DELETE", f"{URL}{row['id']}/")
        assert AuditEntry.objects.get(action="invitation.cancelled").target_id == row["id"]


@pytest.mark.feature("people")
class TestTable:
    HEAD = "email,manager_email,teams,departments,locale\n"

    def test_invites_everyone_in_it(self, admin, unit, it):
        """Saved by a spreadsheet: with a mark at the start, its own line ends, and empty rows at the end."""
        rows = 'Sara@Example.com,huda@example.com,approvers,"IT; الدعم التقني",ar\r\nomar@example.com,,,,\r\n,,,,\r\n'
        response = admin.upload(b"\xef\xbb\xbf" + self.HEAD.replace("\n", "\r\n").encode() + rows.encode())
        assert response.status_code == 201, response.content
        links = {made["email"]: made["link"] for made in response.json()}
        assert links.keys() == {SARA, "omar@example.com"}

        register(links[SARA])
        sara = User.objects.get(email=SARA)
        assert sara.pz_person.manager == admin.user and sara.profile.language == "ar"
        assert unit.members.filter(user=sara).exists() and it.members.filter(user=sara).exists()

    def test_one_bad_row_stops_the_whole_file(self, admin, unit):
        text = self.HEAD + f"{SARA},,Approvers,,\nomar@example.com,,hr-team,,\n"
        preview = admin.upload(text, "?preview=1")
        assert preview.status_code == 200
        problem = {
            "row": 3,
            "column": "teams",
            "value": "hr-team",
            "code": "row_not_a_team",
            "message": "Row 3: 'hr-team' is not a team.",
        }
        assert preview.json() == {
            "rows": [
                {
                    "row": 2,
                    "email": SARA,
                    "manager": None,
                    "teams": [{"id": str(unit.id), "label": "Approvers"}],
                    "departments": [],
                    "locale": None,
                },
                {
                    "row": 3,
                    "email": "omar@example.com",
                    "manager": None,
                    "teams": [],
                    "departments": [],
                    "locale": None,
                },
            ],
            "problems": [problem],
        }
        response = admin.upload(text)
        assert (response.status_code, response.json()["code"]) == (422, "csv_has_problems")
        assert response.json()["details"] == {"problems": [problem]}
        assert not WorkspaceMemberInvite.objects.exists() and not Job.objects.exists()

    def test_a_preview_changes_nothing(self, admin):
        assert admin.upload(self.HEAD + f"{SARA},,,,\n", "?preview=1").json()["problems"] == []
        assert not WorkspaceMemberInvite.objects.exists() and not AuditEntry.objects.exists()

    def test_names_everything_that_is_wrong(self, recruiter, person, unit, it, web):
        give([{"kind": "team", "id": unit.id}], "reader", {"project": web.id})
        with changes.automatic():
            for _ in range(2):
                Team.objects.create(name_en="Twins")
        omar = person("omar").user.email
        rows = [
            "not an address,,,,",
            f"{SARA},nobody@example.com,,HR,fr",
            f"{SARA},,Approvers; twins,,",
            f"{omar},,,,",
            f"{'a' * 60}@{'b' * 60}.{'c' * 60}.{'d' * 60}.{'e' * 60}.com,,,,",
        ]
        response = recruiter.upload(self.HEAD + "\n".join(rows), "?preview=1")
        assert [(each["row"], each["code"]) for each in response.json()["problems"]] == [
            (2, "row_not_an_address"),
            (3, "row_manager_unknown"),
            (3, "row_not_a_language"),
            (3, "row_not_a_department"),
            (4, "row_repeated"),
            (4, "row_confers_more"),
            (4, "row_ambiguous"),
            (5, "row_has_account"),
            (6, "row_not_an_address"),
        ]

    def test_a_cell_that_looks_like_a_formula_is_text(self, admin):
        cells = ['=HYPERLINK("http://x.test")', "+1", "-1", "@SUM(1)", "{row.__class__}"]
        rows = "".join(f'{SARA},,"{cell.replace(chr(34), chr(34) * 2)}",,\n' for cell in cells[:1])
        rows += "".join(f"p{n}@example.com,,{cell},,\n" for n, cell in enumerate(cells[1:]))
        response = admin.upload(self.HEAD + rows, "?preview=1")
        assert response["Content-Type"] == "application/json"
        assert [problem["value"] for problem in response.json()["problems"]] == cells
        assert response.json()["problems"][0]["message"] == f"Row 2: '{cells[0]}' is not a team."

    @pytest.mark.parametrize(
        ("content", "code"),
        [
            (b"email\n" + b"x" * 128 * 1024, "csv_too_large"),
            ("email\n" + "a@example.com\n" * 501, "csv_too_many_rows"),
            ("email\n\x00", "csv_not_text"),
            ("email\nsara@example.com".encode("utf-16"), "csv_not_text"),
            ("name,email\nSara,sara@example.com", "csv_columns"),
            ("teams\nApprovers", "csv_columns"),
            ("email,email\na,b", "csv_columns"),
            ("\n\nemail", "csv_columns"),
            ("email\n\n,,\n", "csv_empty"),
        ],
    )
    def test_a_file_that_is_no_such_table(self, admin, content, code):
        for query in ("", "?preview=1"):
            response = admin.upload(content, query)
            assert (response.status_code, response.json()["code"]) == (422, code)

    def test_too_much_is_refused_before_it_is_read_as_a_table(self, admin, monkeypatch):
        monkeypatch.setattr("projectzero.org.views.plane_invitations.csv.reader", lambda *args: 1 / 0)
        assert admin.upload("email\n" + "a@example.com\n" * 501).status_code == 422

    def test_needs_the_permission(self, person):
        assert person("omar").upload(self.HEAD + f"{SARA},,,,\n", "?preview=1").status_code == 403
