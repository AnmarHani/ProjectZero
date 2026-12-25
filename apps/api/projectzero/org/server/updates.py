# SPDX-License-Identifier: AGPL-3.0-only

"""Asking the updater for an update, and how it goes.

The app never touches Docker. It leaves `request.json` in a folder that it shares with the updater, a service of its
own, which checks the request again and does the work. The updater says that it is there in `updater.json` and how far
it is in `status.json`. Both files are read as if anybody could have written them.
"""

import json
import os
import re
import stat
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from projectzero.core import audit
from projectzero.core.errors import Conflict
from projectzero.core.models import OrgSettings
from projectzero.org.server import releases

REQUEST, STATUS, UPDATER = "request.json", "status.json", "updater.json"
LARGEST = 64 * 1024
LONGEST_MESSAGE = 500
UPDATE, ACTIONS = "update", ("update", "backup")
WAITING, RUNNING, FAILED = "waiting", "running", "failed"
GOING = (WAITING, RUNNING)
STATES = (*GOING, "done", FAILED, "rolled_back")
STEPS = ("check", "pull", "drain", "backup", "migrate", "start", "health", "rollback")
# It says every 30 seconds that it is there.
SILENT_AFTER = timedelta(minutes=2)
# A request that nobody took stands in nobody's way.
UNTAKEN_AFTER = timedelta(minutes=10)
# What runs longer was cut off and will never say so.
CUT_OFF_AFTER = timedelta(hours=3)
# How long the page says how the last one ended.
TOLD_FOR = timedelta(days=7)

audit.register_action("server.update_asked", "instance", keys=("version",))


def updater():
    """ "here", "away" when it should be there and does not answer, or "none"."""
    seen = _moment((_read(UPDATER) or {}).get("seen"))
    if seen and abs(timezone.now() - seen) < SILENT_AFTER:
        return "here"
    return "away" if settings.PZ_UPDATER else "none"


def current():
    """`{id, version, from, state, step, at, message}` of the update that runs or was the last one, or None."""
    status, request = _status(), _request()
    if request and request["action"] == UPDATE and not _is_taken(request, status):
        # Without a step, a failed one was never begun.
        state = WAITING if _is_waiting(request, status) else FAILED
        found = request | {"from": releases.installed(), "state": state, "step": None, "message": ""}
    elif status and status["action"] == UPDATE:
        found = status | ({"state": FAILED} if status["state"] in GOING and _is_cut_off(status) else {})
    else:
        return None
    if found["state"] not in GOING:
        # What went wrong is over once that version runs, and an old success once another one does.
        is_there = found["version"] == releases.installed()
        if is_there != (found["state"] == "done") or timezone.now() - found["at"] > TOLD_FOR:
            return None
    return _shown(found)


def start(actor, version):
    """Ask for an update to this version. Raises when that cannot be."""
    with transaction.atomic():
        row = OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)
        if _is_busy():
            raise Conflict("update_running", message_key="server.update_running")
        if updater() != "here":
            raise Conflict("no_updater", message_key="server.no_updater")
        if version != releases.next_version(row):
            raise Conflict("other_version", message_key="server.other_version")
        audit.record(
            "server.update_asked",
            actor=actor,
            before={"version": releases.installed()},
            after={"version": version},
        )
        at = timezone.now().isoformat(timespec="seconds")
        try:
            _write(REQUEST, {"id": str(uuid4()), "action": UPDATE, "version": version, "at": at})
        except OSError:
            raise Conflict("not_handed_over", message_key="server.not_handed_over") from None


def _is_busy():
    status, request = _status(), _request()
    if request and _is_waiting(request, status):
        return True
    return bool(status) and status["state"] in GOING and not _is_cut_off(status)


def _is_taken(request, status):
    return bool(status) and (status["id"] == request["id"] or status["at"] > request["at"])


def _is_waiting(request, status):
    return not _is_taken(request, status) and timezone.now() - request["at"] < UNTAKEN_AFTER


def _is_cut_off(status):
    return timezone.now() - status["at"] > CUT_OFF_AFTER


def _shown(found):
    return {name: found[name] for name in ("id", "version", "from", "state", "step", "at", "message")}


def _request():
    found = _read(REQUEST) or {}
    asked = {"id": _id(found.get("id")), "action": found.get("action"), "version": found.get("version")}
    asked["at"] = _moment(found.get("at"))
    is_whole = asked["id"] and asked["at"] and asked["action"] in ACTIONS
    return asked if is_whole and (releases.numbers(asked["version"]) or asked["action"] != UPDATE) else None


def _status():
    """What the updater says, if every part of it is what it may be."""
    found = _read(STATUS) or {}
    said = {name: found.get(name) or None for name in ("action", "version", "from", "state", "step")}
    said |= {"id": _id(found.get("id")), "at": _moment(found.get("at")), "message": _line(found.get("message"))}
    versions = [said["version"], said["from"]]
    is_whole = (
        said["id"]
        and said["at"]
        and said["action"] in ACTIONS
        and said["state"] in STATES
        and said["step"] in (None, *STEPS)
        and all(version is None or releases.numbers(version) for version in versions)
        and (said["version"] or said["action"] != UPDATE)
    )
    return said if is_whole else None


def _id(value):
    try:
        return str(UUID(value)) if isinstance(value, str) else None
    except ValueError:
        return None


def _moment(value):
    """A time with its zone, or None."""
    try:
        moment = datetime.fromisoformat(value) if isinstance(value, str) and len(value) < 40 else None
    except ValueError:
        return None
    return moment if moment and moment.tzinfo else None


def _line(value):
    """One line of printable text without an address, which could hold a secret."""
    if not isinstance(value, str):
        return ""
    text = " ".join("".join(each if each.isprintable() else " " for each in value).split())
    return re.sub(r"\w+://\S+", "…", text)[:LONGEST_MESSAGE]


def _read(name):
    """The object in a file of the folder, or None. A link, a pipe or a file that is too large is not read."""
    try:
        file = os.open(Path(settings.PZ_UPDATES_FOLDER, name), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with open(file, "rb") as opened:
            if not stat.S_ISREG(os.fstat(file).st_mode):
                return None
            content = opened.read(LARGEST + 1)
        found = json.loads(content) if len(content) <= LARGEST else None
    except (OSError, ValueError, RecursionError):
        return None
    return found if isinstance(found, dict) else None


def _write(name, content):
    """The updater finds the whole file or none."""
    folder = Path(settings.PZ_UPDATES_FOLDER)
    file, path = tempfile.mkstemp(prefix=f".{name}.", dir=folder)
    try:
        with open(file, "w") as opened:
            json.dump(content, opened)
            opened.flush()
            os.fsync(file)
        os.chmod(path, 0o644)
        os.replace(path, folder / name)
    except OSError:
        os.unlink(path)
        raise
