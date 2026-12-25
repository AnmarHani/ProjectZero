# SPDX-License-Identifier: AGPL-3.0-only

"""The programs that ask for access. Whoever they are, only an address they named before is ever returned to.

The present way is a description: the ID of the program is the https address of a small file about it, and whoever
controls that address is who the program is. Older ones register themselves first, which proves nothing about them.
"""

import re
from datetime import timedelta
from hashlib import sha256
from typing import NamedTuple
from urllib.parse import urlsplit
from uuid import UUID

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from projectzero.auto.flow import outside
from projectzero.auto.flow.steps import Failed
from projectzero.auto.registry import Bad
from projectzero.core.errors import Invalid
from projectzero.org.connect import Wrong
from projectzero.org.models import Program as Registered

LONGEST_NAME = 100
LONGEST_ADDRESS = 1000
MOST_ADDRESSES = 20
UNUSED = timedelta(days=1)
# Anybody on the internet can register, so however many do, they fill no disk.
MOST_UNUSED = 1000
# What the draft on descriptions recommends.
LARGEST = 5 * 1024
SECONDS = 5
KEPT, KEPT_AT_MOST = 5 * 60, 24 * 60 * 60

LOCAL = ("localhost", "127.0.0.1", "[::1]")
# Without the characters that Python and a browser may read differently, so the host shown is the host returned to. And
# ASCII alone, because without regard to case "ı" would pass for an "i".
_REST = r"(?P<rest>[/?][!$-;=?-\[\]-~]*)?"
_SECURE = re.compile(rf"https://(?P<host>[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)(?::\d{{1,5}})?{_REST}", re.I | re.A)
_LOOPBACK = re.compile(rf"http://(?P<host>localhost|127\.0\.0\.1|\[::1\])(?::\d{{1,5}})?{_REST}", re.A)


class Program(NamedTuple):
    id: str
    name: str
    returns: tuple
    # The host of its description, or None for one that registered itself.
    home: str | None


def find(program_id):
    """The program, for a person who has its page open. Reading a description calls the server of the program."""
    if program_id.startswith("https://"):
        return _described(program_id)
    row = _registered().filter(id=_uuid(program_id)).first()
    if row is None:
        raise Invalid("connect_unknown", message_key="connect.unknown")
    return Program(str(row.id), row.name, tuple(row.returns), None)


def host_of(address):
    """Where an address that was accepted leads, as a person should see it."""
    return (_SECURE.fullmatch(address) or _LOOPBACK.fullmatch(address))["host"].lower()


def returns_to(program, address):
    return is_acceptable(address) and any(_is_same(address, known) for known in program.returns)


def is_acceptable(address):
    """https, or this very computer for a program that runs on it."""
    if not isinstance(address, str) or len(address) > LONGEST_ADDRESS:
        return False
    return bool(_SECURE.fullmatch(address) or _LOOPBACK.fullmatch(address))


def _is_same(asked, known):
    """Letter by letter. Only a program on the person's own computer takes whichever port is free (RFC 8252, 7.3)."""
    if asked == known:
        return True
    one, other = _LOOPBACK.fullmatch(asked), _LOOPBACK.fullmatch(known)
    return bool(one and other) and one.groupdict() == other.groupdict()


def register(given):
    """A row for a program that has no description. RFC 7591."""
    if not isinstance(given, dict):
        raise Wrong("invalid_client_metadata", "Send a JSON object.")
    if "authorization_code" not in _list(given, "grant_types", ["authorization_code"]):
        raise Wrong("invalid_client_metadata", "Only the grant type authorization_code starts a connection.")
    addresses = given.get("redirect_uris")
    addresses = addresses[:MOST_ADDRESSES] if isinstance(addresses, list) else []
    # Some programs also name one with a scheme of their own, which any other program on the computer could take.
    returns = [address for address in addresses if is_acceptable(address)]
    if not returns:
        raise Wrong(
            "invalid_redirect_uri",
            "Name an address that begins with https://, or with http:// and localhost, 127.0.0.1 or [::1].",
        )
    name = _name(given["client_name"]) if given.get("client_name") else host_of(returns[0])
    if name is None:
        raise Wrong("invalid_client_metadata", f"client_name is a text of 1 to {LONGEST_NAME} characters.")
    made = Registered.objects.create(name=name, returns=returns)
    unused = Registered.objects.filter(used_at=None)
    unused.filter(created_at__lt=timezone.now() - UNUSED).delete()
    unused.filter(id__in=unused.order_by("-created_at").values("id")[MOST_UNUSED:]).delete()
    return made


def remember_use(program_id):
    """From now on its registration stays."""
    if id := _uuid(program_id):
        Registered.objects.filter(id=id).update(used_at=timezone.now())


def _registered():
    return Registered.objects.filter(Q(created_at__gte=timezone.now() - UNUSED) | Q(used_at__isnull=False))


def _uuid(text):
    try:
        return UUID(text)
    except ValueError:
        return None


def _described(address):
    host = _host_of_description(address)
    key = f"pz:program:{sha256(address.encode()).hexdigest()}"
    if known := cache.get(key):
        return Program(address, known["name"], tuple(known["returns"]), host)
    try:
        answer = outside.call(
            "GET",
            address,
            headers={"accept": "application/json"},
            seconds=SECONDS,
            redirects=0,
            largest=LARGEST,
            trusting=False,
        )
    except (Bad, Failed):
        raise _unreadable(host) from None
    said = answer.data if answer.status == 200 else None
    known = _read(said, address) if isinstance(said, dict) else None
    if known is None:
        raise _unreadable(host)
    cache.set(key, known, _seconds(answer.headers.get("cache-control", "")))
    return Program(address, known["name"], tuple(known["returns"]), host)


def _host_of_description(address):
    """The rules for such an ID: https with a path, and nothing in it that two readers could understand differently."""
    found = _SECURE.fullmatch(address) if len(address) <= LONGEST_ADDRESS else None
    path = urlsplit(address).path if found else ""
    if len(path) < 2 or {".", ".."} & set(path.split("/")):
        raise Invalid("connect_unknown", message_key="connect.unknown")
    return found["host"].lower()


def _read(said, address):
    """What we need of a description, or None if it is not one that a program could be let in with."""
    name = _name(said.get("client_name"))
    returns = [each for each in _list(said, "redirect_uris", [])[:MOST_ADDRESSES] if is_acceptable(each)]
    proofs = _list(said, "token_endpoint_auth_methods_supported", [said.get("token_endpoint_auth_method") or "none"])
    if said.get("client_id") != address or name is None or not returns or "none" not in proofs:
        return None
    if "authorization_code" not in _list(said, "grant_types", ["authorization_code"]):
        return None
    return {"name": name, "returns": returns}


def _unreadable(host):
    return Invalid("connect_unreadable", {"host": host}, message_key="connect.unreadable")


def _list(said, key, usual):
    value = said.get(key)
    return value if isinstance(value, list) else usual


def _name(text):
    """Without what is invisible or turns the direction of the words around it. None when nothing usable is left."""
    if not isinstance(text, str):
        return None
    shown = " ".join("".join(letter for letter in text if letter.isprintable() or letter.isspace()).split())
    return shown if 0 < len(shown) <= LONGEST_NAME else None


def _seconds(cache_control):
    """As long as the other side allows, but no less than a person takes to decide."""
    allowed = re.search(r"\bmax-age=(\d{1,9})", cache_control)
    return min(max(int(allowed[1]) if allowed else 0, KEPT), KEPT_AT_MOST)
