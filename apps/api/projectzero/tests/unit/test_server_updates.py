# SPDX-License-Identifier: AGPL-3.0-only

"""The files that the app shares with the updater are read as if anybody could have written them."""

import json
import os
import ssl
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from django.utils import timezone

from projectzero.org.server import facts, updates

pytestmark = [pytest.mark.unit, pytest.mark.feature("security")]


@pytest.fixture
def folder(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "1.0.0")
    settings.PZ_UPDATES_FOLDER, settings.PZ_UPDATER = str(tmp_path), False
    return tmp_path


def at(**ago):
    return (timezone.now() - timedelta(**ago)).isoformat()


def status(**more):
    usual = {"id": str(uuid4()), "action": "update", "version": "1.1.0", "from": "1.0.0", "state": "running"}
    return {**usual, "step": "pull", "at": at(), "message": "", **more}


def write(folder, name, content):
    (folder / name).write_text(content if isinstance(content, str) else json.dumps(content))


def test_without_a_folder_there_is_no_updater(folder, settings):
    settings.PZ_UPDATES_FOLDER = str(folder / "nowhere")
    assert (updates.updater(), updates.current()) == ("none", None)


@pytest.mark.parametrize(
    "content",
    [
        "",
        "null",
        "[]",
        pytest.param("[" * 50_000, id="deep"),
        '{"state": "done"',
        status(id="1"),
        status(id=None),
        status(action="install"),
        status(action=["update"]),
        status(version="1.1.0\n"),
        status(version="<b>1.1.0</b>"),
        status(version=None),
        status(**{"from": "latest"}),
        status(state="fine"),
        status(state={"done": 1}),
        status(step="rm"),
        status(at="yesterday"),
        status(at="2026-12-25T10:00:00"),
        status(at=5),
    ],
)
def test_a_status_that_is_not_whole_is_none(folder, content):
    write(folder, "status.json", content)
    assert updates.current() is None


def test_a_file_that_is_too_large_is_not_read(folder):
    write(folder, "status.json", status())
    assert updates.current()
    write(folder, "status.json", json.dumps(status()) + " " * updates.LARGEST)
    assert updates.current() is None


def test_a_link_and_a_pipe_are_not_read(folder):
    write(folder, "elsewhere.json", status())
    (folder / "status.json").symlink_to(folder / "elsewhere.json")
    assert updates.current() is None
    (folder / "status.json").unlink()
    os.mkfifo(folder / "status.json")
    assert updates.current() is None


def test_what_the_updater_says_is_one_line_of_text(folder):
    told = "Disk full\n\x1b[31m at https://key@example.com/a " + "x" * 5000
    write(folder, "status.json", status(state="failed", message=told, extra="?"))
    shown = updates.current()
    assert set(shown) == {"id", "version", "from", "state", "step", "at", "message"}
    assert shown["message"].startswith("Disk full [31m at … xxx") and len(shown["message"]) == updates.LONGEST_MESSAGE
    write(folder, "status.json", status(state="failed", message=["no"]))
    assert updates.current()["message"] == ""


@pytest.mark.parametrize(
    "runs, state, is_shown",
    [
        ("1.0.0", "failed", True),
        ("1.0.0", "rolled_back", True),
        ("1.1.0", "failed", False),
        ("1.1.0", "done", True),
        ("1.2.0", "done", False),
    ],
)
def test_how_long_the_end_of_an_update_is_told(folder, monkeypatch, runs, state, is_shown):
    monkeypatch.setenv("APP_VERSION", runs)
    write(folder, "status.json", status(state=state))
    assert bool(updates.current()) is is_shown
    write(folder, "status.json", status(state=state, at=at(days=8)))
    assert updates.current() is None


def test_what_was_cut_off_does_not_run_for_ever(folder):
    write(folder, "status.json", status(at=at(hours=4)))
    assert updates.current()["state"] == "failed"
    assert not updates._is_busy()


def test_a_request_that_nobody_took_stands_in_nobodys_way(folder):
    request = {"id": str(uuid4()), "action": "update", "version": "1.1.0", "at": at(minutes=1)}
    write(folder, "request.json", request)
    assert updates.current()["state"] == "waiting" and updates._is_busy()
    write(folder, "status.json", status(id=request["id"], state="rolled_back"))
    assert updates.current()["state"] == "rolled_back" and not updates._is_busy()
    (folder / "status.json").unlink()
    write(folder, "request.json", request | {"at": at(minutes=11)})
    found = updates.current()
    assert (found["state"], found["step"]) == ("failed", None) and not updates._is_busy()


def test_a_backup_blocks_an_update_and_is_not_shown_as_one(folder):
    write(folder, "status.json", status(action="backup", version=""))
    assert updates.current() is None and updates._is_busy()


@pytest.mark.parametrize("minutes, found", [(0, "here"), (3, "away"), (-9, "away"), (None, "away")])
def test_whether_the_updater_is_there(folder, settings, minutes, found):
    settings.PZ_UPDATER = True
    write(folder, "updater.json", {"seen": 7 if minutes is None else at(minutes=minutes), "version": "1.0.0"})
    assert updates.updater() == found


def test_the_certificate_that_is_shown_to_browsers(monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Harbour Certificates")])
    ends = datetime(2027, 3, 1, tzinfo=UTC)
    made = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(ends - timedelta(days=90))
        .not_valid_after(ends)
        .sign(key, hashes.SHA256())
    )

    class Opened:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def getpeercert(self, binary_form):
            return made.public_bytes(serialization.Encoding.DER)

    monkeypatch.setattr(facts.socket, "create_connection", lambda address, seconds: Opened())
    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", lambda self, connection, server_hostname: connection)
    found = facts._certificate(urlsplit("https://desk.example.com"))
    assert found == {"issuer": "Harbour Certificates", "expires_at": "2027-03-01T00:00:00+00:00"}
    assert facts._certificate(urlsplit("https://desk.example.com:port")) is None
