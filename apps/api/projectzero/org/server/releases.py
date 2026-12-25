# SPDX-License-Identifier: AGPL-3.0-only

"""Whether there is a newer version ("Outgoing calls").

Nobody is asked until an admin switches the daily check on or presses "Check now". Then the server asks for the newest
release at `PZ_RELEASES_URL`, and for the file `release.json` that belongs to it. The request says nothing about this
server, not even its version. The answers are only believed as far as they have the form of a release, and nothing of
them is ever run or opened here.
"""

import json
import logging
import os
import re
import time
from urllib.parse import urljoin, urlsplit

import httpx
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from projectzero.core import audit, i18n, jobs, notify
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_SETTINGS_MANAGE, ORGANIZATION
from projectzero.org import access

# What GitHub calls the file with the facts about a release.
FACTS = "release.json"
VERSION = r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}"
LARGEST = 1024 * 1024
SECONDS, SECONDS_IN_ALL = 10, 30
MOST_REDIRECTS = 3
REFUSALS = {401: "refused", 403: "refused", 404: "not_found", 429: "refused"}

JOB, NOTICE = "org.releases", "server.new_version"

notify.register_kind(NOTICE, about_item=False)
audit.register_action("server.settings_changed", "organization", keys=("check_releases",))

# In debug mode httpx writes every address to the log, and the one of a file can hold a key.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

# For tests, which put a fake GitHub here. Nothing else sets it.
transport = None


class Failed(Exception):
    """`not_reachable`, `not_found`, `refused` or `not_understood`. `server.check_<code>` explains it."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def numbers(version):
    """`(1, 2, 0)` of "1.2.0", None for anything else."""
    if not isinstance(version, str) or not re.fullmatch(VERSION, version):
        return None
    return tuple(int(part) for part in version.split("."))


def installed():
    """The version that runs here, or "" when it is not a released one."""
    version = os.environ.get("APP_VERSION", "").strip().removeprefix("v")
    return version if numbers(version) else ""


def shown(row, locale):
    """What the page says about versions. `state` is "unknown", "unchecked", "current" or "newer"."""
    kept, now = row.release, installed()
    latest, state = None, "current"
    if not now:
        state = "unknown"
    elif not kept.get("version"):
        state = "unchecked"
    elif numbers(kept["version"]) > numbers(now):
        state, latest = "newer", _way_to(kept, now)
    return {
        "version": now,
        "state": state,
        "latest": latest,
        "check": {
            "automatic": row.check_releases,
            "checked_at": kept.get("checked_at"),
            "problem": i18n.t(f"server.check_{kept['problem']}", locale) if kept.get("problem") else None,
        },
    }


def _way_to(kept, now):
    is_direct = numbers(kept["min_from"]) <= numbers(now)
    return {
        "version": kept["version"],
        "notes_url": kept["notes_url"],
        # The version to install now: this one, or the one that has to come before it.
        "next": kept["version"] if is_direct else kept["min_from"],
        "is_major": numbers(kept["version"])[0] > numbers(now)[0],
    }


def next_version(row):
    """The only version that the button may install, or None."""
    latest = shown(row, "en")["latest"]
    return latest and latest["next"]


def switch(actor, automatic):
    with transaction.atomic():
        row = _locked()
        if row.check_releases == automatic:
            return
        audit.record(
            "server.settings_changed",
            actor=actor,
            target_id=row.id,
            before={"check_releases": row.check_releases},
            after={"check_releases": automatic},
        )
        row.check_releases = automatic
        row.save(update_fields=["check_releases", "updated_at"])


def check():
    """Ask now and keep the answer. When there is none, what was known before stays, with the reason."""
    try:
        found = {**fetch(), "problem": None}
    except Failed as failed:
        found = {"problem": failed.code}
    with transaction.atomic():
        row = _locked()
        row.release |= {**found, "checked_at": timezone.now().isoformat(timespec="seconds")}
        row.save(update_fields=["release", "updated_at"])


def queue():
    """Once a day. Nothing happens while the check is switched off."""
    if OrgSettings.get().check_releases:
        jobs.enqueue(JOB, {}, dedupe_key=JOB)


@jobs.handler(JOB)
def check_and_tell(payload):
    if not OrgSettings.get().check_releases:
        return
    check()
    with transaction.atomic():
        row = _locked()
        latest = shown(row, "en")["latest"]
        if not latest or row.release.get("told") == latest["version"]:
            return
        notify.send(
            NOTICE,
            access.holders(ORG_SETTINGS_MANAGE, {ORGANIZATION: True}),
            place={ORGANIZATION: True},
            title_key="server.new_title",
            text_key="server.new_text",
            params={"version": latest["version"]},
            open={"type": "settings", "page": "server"},
        )
        row.release["told"] = latest["version"]
        row.save(update_fields=["release", "updated_at"])


def _locked():
    return OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)


def fetch():
    """`{version, notes_url, min_from}` of the newest release."""
    start, until = settings.PZ_RELEASES_URL, time.monotonic() + SECONDS_IN_ALL
    with httpx.Client(
        headers={"User-Agent": "ProjectZero", "Accept-Encoding": "identity"},
        timeout=SECONDS,
        # Each step is looked at in `_ask`.
        follow_redirects=False,
        # Only the proxy that the deployment names for us, not one from the environment.
        trust_env=False,
        proxy=os.environ.get("PZ_OUTBOUND_PROXY") or None,
        transport=transport,
    ) as http:
        release = _ask(http, start, "application/vnd.github+json", until)
        tag = release.get("tag_name")
        version = tag.removeprefix("v") if isinstance(tag, str) else None
        if not numbers(version) or release.get("draft") or release.get("prerelease"):
            raise Failed("not_understood")
        files = release.get("assets") if isinstance(release.get("assets"), list) else []
        address = next(
            (each.get("url") for each in files if isinstance(each, dict) and each.get("name") == FACTS), None
        )
        # The token goes along, so the file has to be where the release is.
        if not _is_safe(address) or urlsplit(address).netloc != urlsplit(start).netloc:
            raise Failed("not_understood")
        facts = _ask(http, address, "application/octet-stream", until)
    found = {name: facts.get(name) for name in ("version", "notes_url", "min_from")}
    is_whole = found["version"] == version and numbers(found["min_from"]) and _is_safe(found["notes_url"])
    if not is_whole or numbers(found["min_from"]) > numbers(version):
        raise Failed("not_understood")
    return found


def _ask(http, address, accept, until):
    """The JSON object at the address. Follows a few redirects, never to an address without encryption."""
    host = urlsplit(address).netloc
    for _ in range(MOST_REDIRECTS + 1):
        if not _is_safe(address):
            raise Failed("not_understood")
        headers = {"Accept": accept}
        # GitHub keeps files somewhere else, with a key of their own in the address.
        if settings.PZ_RELEASES_TOKEN and urlsplit(address).netloc == host:
            headers["Authorization"] = f"Bearer {settings.PZ_RELEASES_TOKEN}"
        try:
            with http.stream("GET", address, headers=headers) as answer:
                if answer.is_redirect:
                    address = urljoin(address, answer.headers.get("Location", ""))
                    continue
                if answer.status_code != 200:
                    raise Failed(REFUSALS.get(answer.status_code, "not_reachable"))
                return _read(answer, until)
        except httpx.InvalidURL:
            raise Failed("not_understood") from None
        except httpx.HTTPError:
            raise Failed("not_reachable") from None
    raise Failed("not_understood")


def _read(answer, until):
    # Nothing packed was asked for, and a small packed answer can be endless.
    if answer.headers.get("Content-Encoding", "identity") != "identity":
        raise Failed("not_understood")
    content = b""
    for part in answer.iter_bytes():
        content += part
        if len(content) > LARGEST:
            raise Failed("not_understood")
        if time.monotonic() > until:
            raise Failed("not_reachable")
    try:
        found = json.loads(content)
    except (ValueError, RecursionError):
        found = None
    if not isinstance(found, dict):
        raise Failed("not_understood")
    return found


def _is_safe(address):
    """An address with encryption, a host and no name or password in it."""
    if not isinstance(address, str) or len(address) > 2000 or not re.fullmatch(r"https://[!-~]+", address):
        return False
    try:
        parts = urlsplit(address)
        return bool(parts.hostname) and "@" not in parts.netloc and parts.port != 0
    except ValueError:
        return False
