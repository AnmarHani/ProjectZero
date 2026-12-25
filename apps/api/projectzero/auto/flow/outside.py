# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Calls to other servers. Every step goes through here, and nothing here is told to a log.

The address is checked and then used as it was checked, by the guard that webhooks have too. A secret goes only to the
hosts it was given for, only encrypted, and not along with a redirect that leads somewhere else."""

import ctypes
import json
import logging
import re
import time
from dataclasses import dataclass
from threading import Thread
from typing import NamedTuple
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import requests
from django.conf import settings
from urllib3.exceptions import NewConnectionError

from projectzero.auto.flow import values
from projectzero.auto.flow.steps import Failed
from projectzero.auto.registry import Bad
from projectzero.core.models import OrgSettings
from plane.utils import url_security
from plane.utils.ip_address import resolve_and_validate

CONNECT_SECONDS, SECONDS = 10, 30
LARGEST = 1024 * 1024
MOST_REDIRECTS = 5
REDIRECTS = (301, 302, 303, 307, 308)
SECRET_NAME = re.compile(r"key|token|secret|auth|signature|cookie|passw|session|forwarded|real-ip")
# What says nothing about who calls.
_NEUTRAL = ("accept", "content-type", "user-agent")
_HOST = re.compile(r"[a-z0-9_-]+(?:\.[a-z0-9_-]+)*|[0-9a-f:.]*:[0-9a-f:.]*")
_USUAL = {"http": 80, "https": 443}

# In debug mode it writes the path of every call, which for some services is the secret.
logging.getLogger("urllib3").setLevel(logging.WARNING)


@dataclass(frozen=True)
class Secret:
    """What proves who calls."""

    hosts: tuple
    headers: dict
    # The texts that give it away, to be taken out of every answer.
    words: tuple

    def hide(self, value):
        if isinstance(value, str):
            for word in self.words:
                value = value.replace(word, "…")
            return value
        if isinstance(value, dict):
            return {self.hide(key): self.hide(each) for key, each in value.items()}
        return [self.hide(each) for each in value] if isinstance(value, list) else value


def secret_of(hosts, headers, *texts):
    """A secret with every way in which an answer could repeat it. One of three characters would hide half the text."""
    words = {form for text in texts for form in (text, quote(text, safe="")) if len(text) > 3}
    return Secret(tuple(hosts), headers, tuple(sorted(words, key=len, reverse=True)))


class Answer(NamedTuple):
    status: int
    headers: dict
    content: bytes

    @property
    def text(self):
        return self.content.decode("utf-8", "replace")

    @property
    def data(self):
        """What it says as JSON, or None."""
        try:
            return values.read_json(self.text)
        except ValueError:
            return None


def not_allowed(user_id=None, place=None):
    """Why no step may call another service: an admin turned that off."""
    return None if OrgSettings.get().automation_web else "not_allowed_here"


def address_of(text):
    """`(address, host)`: the address as it is called, and the server as a connection names it, with an unusual port."""
    try:
        parts = urlsplit(text.strip())
        host, port = parts.hostname or "", parts.port
        host = host if ":" in host else host.rstrip(".").encode("idna").decode()
    except ValueError:
        raise Bad("bad_address") from None
    # A name and password in the address would be shown in every run.
    if parts.scheme not in _USUAL or not _HOST.fullmatch(host) or "@" in parts.netloc:
        raise Bad("bad_address")
    where = f"[{host}]" if ":" in host else host
    where = where if port in (None, _USUAL[parts.scheme]) else f"{where}:{port}"
    return urlunsplit((parts.scheme, where, parts.path or "/", parts.query, "")), where


def call(
    method,
    address,
    *,
    headers=None,
    data=None,
    secret=None,
    seconds=SECONDS,
    stay=True,
    redirects=MOST_REDIRECTS,
    largest=LARGEST,
    trusting=True,
):
    """The `Answer`, whatever its status. `Failed` when there is none. `stay` refuses a redirect to another server.

    The settings of this server name hosts and networks inside the organization that may be called. Whoever chose those
    addresses trusts them. For one that anybody may choose, `trusting=False` leaves them out."""
    address, host = address_of(address)
    if secret and host not in secret.hosts:
        raise Failed("wrong_host")
    if secret and not _is_private_enough(address):
        raise Failed("needs_https")
    until = time.monotonic() + seconds
    limits = stay, redirects, largest, trusting
    return _within(seconds + 1, lambda: _follow(method, address, headers or {}, data, secret, until, *limits))


def _within(seconds, work):
    """A server that sends one byte now and then never runs into a timeout of the socket. So the clock is watched from
    here, and the thread is told to end."""
    made = []

    def run():
        try:
            made.append(work())
        except (Exception, SystemExit) as error:
            made.append(error)

    thread = Thread(target=run, daemon=True)
    thread.start()
    thread.join(seconds)
    if not made:
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(thread.ident), ctypes.py_object(SystemExit))
        raise Failed("too_slow")
    if isinstance(made[0], Exception):
        raise made[0]
    return made[0]


def _follow(method, address, headers, data, secret, until, stay, redirects, largest, trusting):
    headers = {"user-agent": "Automation", **{name.lower(): value for name, value in headers.items()}}
    address, host = address_of(address)
    for _ in range(redirects + 1):
        is_ours = secret and host in secret.hosts and _is_private_enough(address)
        response = _send(method, address, {**headers, **(secret.headers if is_ours else {})}, data, until, trusting)
        target = response.headers.get("location") if response.status_code in REDIRECTS else None
        if not target:
            return _read(response, until, largest)
        response.close()
        before = host, urlsplit(address).scheme
        try:
            address, host = address_of(urljoin(address, target))
        except (Bad, ValueError):
            break
        if response.status_code == 303 or response.status_code < 303 and method == "POST":
            method, data = "GET", None
            headers.pop("content-type", None)
        if before != (host, urlsplit(address).scheme):
            if stay:
                raise Failed("wrong_host")
            if data:
                raise Failed("moved_away")
            headers = {name: value for name, value in headers.items() if name in _NEUTRAL}
    raise Failed("cannot_reach")


def _is_private_enough(address):
    """Encrypted, or to a server that the settings of this server trust."""
    parts = urlsplit(address)
    return parts.scheme == "https" or parts.hostname in _trusted()


def _trusted():
    return {host.rstrip(".").lower() for host in settings.WEBHOOK_ALLOWED_HOSTS if host}


def _send(method, address, headers, data, until, trusting):
    """The guard's own function tries the next address of a server after any failure, and would send twice what has
    arrived. Here the next one gets its turn only when no connection was made."""
    scheme, host, port, path, _ = url_security._split_target(address)
    try:
        if trusting:
            ips = resolve_and_validate(host, settings.WEBHOOK_ALLOWED_IPS, require_safe=host not in _trusted())
        else:
            ips = resolve_and_validate(host)
    except ValueError:
        # A name that nobody knows and one inside our own network look the same.
        raise Failed("cannot_reach") from None
    # As bytes, because a text could only hold Latin letters.
    sent = {name: value.encode() if isinstance(value, str) else value for name, value in headers.items()}
    for ip in ips:
        left = max(until - time.monotonic(), 0.1)
        try:
            return url_security._request_to_ip(
                method,
                scheme,
                host,
                ip,
                port,
                path,
                headers=sent,
                timeout=(min(CONNECT_SECONDS, left), left),
                data=data,
                stream=True,
            )
        except (requests.RequestException, ValueError) as error:
            if not _never_connected(error):
                raise Failed("too_slow" if isinstance(error, requests.Timeout) else "cannot_reach") from None
    raise Failed("cannot_reach")


def _never_connected(error):
    reason = getattr(error.args[0], "reason", None) if error.args else None
    return isinstance(error, requests.ConnectTimeout) or isinstance(reason, NewConnectionError)


def _read(response, until, largest):
    try:
        content, is_cut = url_security.read_capped_body(response, largest, max(until - time.monotonic(), 0.1))
    except (requests.RequestException, ValueError) as error:
        raise Failed("too_slow" if isinstance(error, requests.Timeout) else "cannot_reach") from None
    if is_cut:
        raise Failed("answer_too_large" if len(content) >= largest else "too_slow")
    headers = {name.lower(): value[:500] for name, value in response.headers.items()}
    kept = [(name, value) for name, value in headers.items() if not SECRET_NAME.search(name)]
    return Answer(response.status_code, dict(kept[:50]), content)


def check(answer, secret=None):
    """The same answer, or `Failed` with what the other side says about it."""
    if answer.status < 400:
        return answer
    refuse(answer, secret)


def refuse(answer, secret=None, output=None):
    code = {401: "refused", 403: "refused", 429: "busy"}.get(answer.status, "answered_error")
    said = " ".join(_complaint(answer).split())
    raise Failed(code, f"{answer.status}: {secret.hide(said) if secret else said}"[:500].rstrip(": "), output)


def _complaint(answer):
    told = answer.data
    for part in ("error", "message") if isinstance(told, dict) else ():
        found = told.get(part)
        found = found.get("message") if isinstance(found, dict) else told.get("error_description") or found
        if isinstance(found, str):
            return found
    # A whole page says less than its number.
    return "" if answer.text.lstrip().startswith("<") else answer.text[:2000]


def as_json(value):
    return {"content-type": "application/json"}, json.dumps(value, ensure_ascii=False).encode()
