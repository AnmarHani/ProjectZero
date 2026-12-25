# SPDX-License-Identifier: AGPL-3.0-only

import json
import socket
from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.org import server_tasks
from projectzero.org.server import facts, releases, updates
from projectzero.tests.give import ORG, give
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("privacy")]

PAGE = "/api/pz/settings/server/"
RELEASES, UPDATE = PAGE + "releases/", PAGE + "update/"
HOST = "https://releases.example.com"
LATEST, FILE = f"{HOST}/repos/desk/releases/latest", f"{HOST}/repos/desk/releases/assets/7"
NOTES = "https://releases.example.com/notes/1.1.0"


class FakeReleases:
    """Answers as GitHub does. A test changes `release`, `facts` or `answers`, which maps an address to an answer."""

    def __init__(self):
        self.asked, self.answers = [], {}
        self.release = {"tag_name": "v1.1.0", "assets": [{"name": "release.json", "url": FILE}]}
        self.facts = {"version": "1.1.0", "notes_url": NOTES, "min_from": "1.0.0", "images": {}}

    def __call__(self, request):
        self.asked.append(request)
        answer = self.answers.get(str(request.url)) or {LATEST: self.release, FILE: self.facts}[str(request.url)]
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)


@pytest.fixture
def github(monkeypatch, settings):
    fake = FakeReleases()
    monkeypatch.setattr(releases, "transport", httpx.MockTransport(fake))
    monkeypatch.delenv("PZ_OUTBOUND_PROXY", raising=False)
    monkeypatch.setenv("APP_VERSION", "v1.0.0")
    settings.PZ_RELEASES_URL, settings.PZ_RELEASES_TOKEN = LATEST, ""
    return fake


@pytest.fixture
def folder(settings, tmp_path):
    settings.PZ_UPDATES_FOLDER, settings.PZ_UPDATER = str(tmp_path), True
    return tmp_path


@pytest.fixture
def huda(workspace, make_user):
    person = make_user("huda@example.com")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def call(huda, github, folder):
    def run(method, url, body=None, status=200, by=huda):
        client = Client()
        client.force_login(by)
        answer = client.generic(method, url, json.dumps(body or {}), content_type="application/json")
        assert answer.status_code == status, answer.content
        return answer.json()

    return run


def now(**ago):
    return (timezone.now() - timedelta(**ago)).isoformat()


@pytest.fixture
def say(folder):
    """The updater writes one of its files."""

    def write(name, content):
        text = content if isinstance(content, str) else json.dumps(content)
        (folder / name).write_text(text)

    write("updater.json", {"seen": now(), "version": "1.0.0"})
    return write


def status(**more):
    usual = {"id": str(uuid4()), "action": "update", "version": "1.1.0", "from": "1.0.0", "state": "running"}
    return {**usual, "step": "backup", "at": now(), "message": "", **more}


def test_only_who_manages_the_settings_opens_it(call, workspace, make_user, huda):
    sara, omar = make_user("sara@example.com"), make_user("omar@example.com")
    give(omar, ["org.jobs.read"], ORG)
    for person in (sara, omar):
        for method, url in (
            ("GET", PAGE),
            ("GET", RELEASES),
            ("PUT", RELEASES),
            ("POST", RELEASES),
            ("GET", UPDATE),
            ("POST", UPDATE),
        ):
            call(method, url, status=403, by=person)
        assert "server" not in call("GET", "/api/pz/me/", by=person)["settings_pages"]
    assert "server" in call("GET", "/api/pz/me/", by=huda)["settings_pages"]
    assert Client().get(PAGE).status_code == 401


def test_the_page_shows_the_server_and_asks_nobody_outside(call, github, settings, monkeypatch):
    settings.WEB_URL, settings.PZ_TLS = "http://desk.example.com", "nonsense"
    monkeypatch.setitem(facts.health.CHECKS, "database", lambda: 1 / 0)
    monkeypatch.setattr(facts, "_storage", lambda: None)
    found = call("GET", PAGE)
    assert (found["version"], found["state"], found["latest"]) == ("1.0.0", "unchecked", None)
    assert found["check"] == {"automatic": False, "checked_at": None, "problem": None}
    assert (found["updater"], found["update"]) == ("away", None)
    assert found["https"] == {"way": "proxy", "domain": "desk.example.com", "is_on": False, "certificate": None}
    assert found["services"] == {"database": False, "cache": True, "broker": True, "storage": True}
    assert found["backups"]["warning"] == "stale"
    assert found["memory"]["total"] > found["memory"]["available"] > 0
    assert found["disk"]["total"] > found["disk"]["free"] > 0
    assert github.asked == []


def test_a_certificate_that_cannot_be_read_stops_nothing(call, settings, monkeypatch):
    settings.WEB_URL, settings.PZ_TLS = "https://desk.example.com", "auto"
    asked = []

    def refuse(address, seconds):
        asked.append((address, seconds))
        raise TimeoutError

    monkeypatch.setattr(facts, "socket", type("Net", (), {"create_connection": staticmethod(refuse)}))
    monkeypatch.setattr(facts, "services", dict)
    assert call("GET", PAGE)["https"] == {
        "way": "auto",
        "domain": "desk.example.com",
        "is_on": True,
        "certificate": None,
    }
    assert asked == [(("desk.example.com", 443), facts.SECONDS)]
    monkeypatch.setattr(facts, "socket", socket)


# The check


def test_check_now_says_nothing_about_this_server(call, github):
    found = call("POST", RELEASES)
    latest = {"version": "1.1.0", "notes_url": NOTES, "next": "1.1.0", "is_major": False}
    assert (found["state"], found["latest"], found["check"]["problem"]) == ("newer", latest, None)
    assert found["check"]["checked_at"] and call("GET", RELEASES) == found
    assert [str(request.url) for request in github.asked] == [LATEST, FILE]
    for request in github.asked:
        headers = set(request.headers) - {"host", "connection"}
        assert headers == {"accept", "accept-encoding", "user-agent"}
        assert (request.headers["user-agent"], request.content) == ("ProjectZero", b"")


@pytest.mark.parametrize(
    "runs, min_from, state, following",
    [
        ("1.1.0", "1.0.0", "current", None),
        ("1.10.0", "1.0.0", "current", None),
        ("1.0.9", "1.0.0", "newer", "1.1.0"),
        ("0.9.0", "1.0.0", "newer", "1.0.0"),
        ("", "1.0.0", "unknown", None),
        ("my-build", "1.0.0", "unknown", None),
    ],
)
def test_which_version_comes_next(call, github, monkeypatch, runs, min_from, state, following):
    monkeypatch.setenv("APP_VERSION", runs)
    github.facts["min_from"] = min_from
    found = call("POST", RELEASES)
    assert (found["state"], found["latest"] and found["latest"]["next"]) == (state, following)


def test_the_token_stays_with_the_place_it_is_for(call, github, settings):
    settings.PZ_RELEASES_TOKEN = "secret-1"
    elsewhere = "https://files.example.net/release.json?key=1"
    github.answers = {
        FILE: httpx.Response(302, headers={"Location": elsewhere}),
        elsewhere: github.facts,
    }
    assert call("POST", RELEASES)["state"] == "newer"
    told = [(request.url.host, request.headers.get("authorization")) for request in github.asked]
    assert told == [
        ("releases.example.com", "Bearer secret-1"),
        ("releases.example.com", "Bearer secret-1"),
        ("files.example.net", None),
    ]


@pytest.mark.parametrize(
    "answer, problem",
    [
        (httpx.ConnectError("no way"), "not_reachable"),
        (httpx.ReadTimeout("too slow"), "not_reachable"),
        (httpx.Response(500), "not_reachable"),
        (httpx.Response(404), "not_found"),
        (httpx.Response(403), "refused"),
        (httpx.Response(200, content=b"[" * 50_000), "not_understood"),
        (httpx.Response(200, content=b'{"tag_name": "' + b"1" * releases.LARGEST), "not_understood"),
        (httpx.Response(200, json=["v1.1.0"]), "not_understood"),
        (httpx.Response(200, stream=httpx.ByteStream(b"{}"), headers={"Content-Encoding": "gzip"}), "not_understood"),
        (httpx.Response(302, headers={"Location": "http://releases.example.com/plain"}), "not_understood"),
        (httpx.Response(302, headers={"Location": "file:///etc/passwd"}), "not_understood"),
        (httpx.Response(302, headers={"Location": LATEST}), "not_understood"),
    ],
)
def test_an_answer_that_is_no_release_changes_nothing(call, github, answer, problem):
    known = call("POST", RELEASES)["latest"]
    github.answers = {LATEST: answer}
    found = call("POST", RELEASES)
    assert found["latest"] == known
    assert found["check"]["problem"] == releases.i18n.t(f"server.check_{problem}", "en")


@pytest.mark.parametrize(
    "release",
    [
        {"tag_name": "v1.1"},
        {"tag_name": "v1.1.0-rc1"},
        {"tag_name": "1.1.0\n"},
        {"tag_name": "v1.1.٠"},
        {"tag_name": ["1.1.0"]},
        {"prerelease": True},
        {"assets": []},
        {"assets": "release.json"},
        {"assets": [None, {"name": "release.json"}]},
        {"assets": [{"name": "release.json", "url": "https://elsewhere.example.com/release.json"}]},
        {"assets": [{"name": "release.json", "url": "http://releases.example.com/release.json"}]},
    ],
)
def test_a_release_that_is_not_whole(call, github, release):
    github.release |= release
    assert call("POST", RELEASES)["state"] == "unchecked"


@pytest.mark.parametrize(
    "told",
    [
        {"version": "1.2.0"},
        {"min_from": None},
        {"min_from": "1.2.0"},
        {"notes_url": "javascript:alert(1)"},
        {"notes_url": "http://releases.example.com/notes"},
        {"notes_url": "https://user:pass@releases.example.com/notes"},
        {"notes_url": "https://releases.example.com/a b"},
    ],
)
def test_facts_that_do_not_fit(call, github, told):
    github.facts |= told
    assert call("POST", RELEASES)["state"] == "unchecked"


@pytest.mark.feature("audit")
def test_the_daily_check_is_off_until_an_admin_switches_it_on(call, github, huda):
    def day():
        server_tasks.check_releases()
        Job.objects.filter(kind=releases.JOB).update(run_at=timezone.now())
        jobs.run_due()

    day()
    assert github.asked == [] and not Job.objects.filter(kind=releases.JOB).exists()

    for _ in range(2):
        assert call("PUT", RELEASES, {"automatic": True})["check"]["automatic"] is True
    entry = AuditEntry.objects.get(action="server.settings_changed")
    assert (entry.actor_id, entry.before, entry.after) == (
        huda.id,
        {"check_releases": False},
        {"check_releases": True},
    )
    assert github.asked == [], "switching it on asks nobody yet"

    day()
    day()
    notice = Notification.objects.get()
    assert (notice.receiver_id, notice.title) == (huda.id, "Version 1.1.0 is available")
    assert notice.data["pz"]["open"] == {"type": "settings", "page": "server"}

    github.release["tag_name"], github.facts["version"] = "v1.2.0", "1.2.0"
    day()
    assert Notification.objects.count() == 2

    call("PUT", RELEASES, {"automatic": False})
    asked = len(github.asked)
    day()
    assert len(github.asked) == asked


def test_a_check_that_fails_is_no_failed_job(call, github):
    call("PUT", RELEASES, {"automatic": True})
    github.answers = {LATEST: httpx.ConnectError("no way")}
    server_tasks.check_releases()
    jobs.run_due()
    assert Job.objects.get(kind=releases.JOB).state == Job.State.DONE
    assert call("GET", RELEASES)["check"]["problem"]


# The update


@pytest.mark.feature("audit")
def test_an_update_is_handed_to_the_updater(call, folder, say, huda):
    call("POST", RELEASES)
    found = call("POST", UPDATE, {"version": "1.1.0"})
    asked = json.loads((folder / "request.json").read_text())
    assert set(asked) == {"id", "action", "version", "at"}
    assert (asked["action"], asked["version"]) == ("update", "1.1.0")
    assert (found["updater"], found["update"]["id"], found["update"]["state"]) == ("here", asked["id"], "waiting")
    assert sorted(path.name for path in folder.iterdir()) == ["request.json", "updater.json"]
    entry = AuditEntry.objects.get(action="server.update_asked")
    assert (entry.actor_id, entry.before, entry.after) == (huda.id, {"version": "1.0.0"}, {"version": "1.1.0"})

    assert call("POST", UPDATE, {"version": "1.1.0"}, status=409)["code"] == "update_running"
    say("status.json", status(id=asked["id"], step="migrate"))
    assert call("GET", UPDATE)["update"].items() >= {"state": "running", "step": "migrate"}.items()
    assert call("POST", UPDATE, {"version": "1.1.0"}, status=409)["code"] == "update_running"
    say("status.json", status(id=asked["id"], state="rolled_back", step="rollback", message="The app did not start"))
    assert call("GET", UPDATE)["update"].items() >= {"state": "rolled_back", "message": "The app did not start"}.items()
    call("POST", UPDATE, {"version": "1.1.0"})


def test_nothing_starts_without_an_updater(call, folder, say, settings):
    call("POST", RELEASES)
    say("updater.json", {"seen": now(minutes=5)})
    assert call("POST", UPDATE, {"version": "1.1.0"}, status=409)["code"] == "no_updater"
    settings.PZ_UPDATER = False
    assert call("GET", UPDATE)["updater"] == "none"
    assert not (folder / "request.json").exists() and not AuditEntry.objects.exists()


@pytest.mark.parametrize("version", ["1.0.0", "0.9.0", "1.2.0"])
def test_only_the_version_that_comes_next_is_installed(call, folder, say, version):
    call("POST", RELEASES)
    assert call("POST", UPDATE, {"version": version}, status=409)["code"] == "other_version"
    assert not (folder / "request.json").exists()


@pytest.mark.parametrize("version", [None, "", "1.1", "1.1.0\n1", "1.1.0; reboot", "../1.1.0", 1, ["1.1.0"]])
def test_a_version_is_a_version(call, folder, say, version):
    call("POST", RELEASES)
    call("POST", UPDATE, {"version": version}, status=422)
    assert not (folder / "request.json").exists()


def test_a_folder_that_cannot_be_written_leaves_no_entry(call, say, monkeypatch):
    call("POST", RELEASES)
    monkeypatch.setattr(updates.tempfile, "mkstemp", lambda **given: (_ for _ in ()).throw(PermissionError()))
    assert call("POST", UPDATE, {"version": "1.1.0"}, status=409)["code"] == "not_handed_over"
    assert not AuditEntry.objects.exists()


def test_the_switch_is_shown_with_what_was_known(call):
    OrgSettings.get()
    assert call("PUT", RELEASES, {"automatic": "perhaps"}, status=422)
    assert call("GET", RELEASES)["check"]["automatic"] is False
