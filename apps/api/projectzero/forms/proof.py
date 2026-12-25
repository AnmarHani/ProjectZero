# SPDX-License-Identifier: AGPL-3.0-only

"""What keeps programs from filling a public form, without a word to any other server.

The browser gets a sum to work out: which number, added to this text, gives this SHA-256? It takes a phone about half a
second, and a program that sends thousands of answers takes as long for each of them. The sum is signed, belongs to one
form, ends after a while and counts once. Beside it there is a limit for each address in an hour. The address is kept
only in the cache, as a keyed hash, and never comes near an answer.
"""

import hashlib
import secrets
import time
from ipaddress import ip_address, ip_network

from django.core.cache import cache
from django.utils.crypto import constant_time_compare, salted_hmac

from projectzero.core.errors import Invalid, PzError

MOST = 50_000
SECONDS = 2 * 3600
A_VISITOR, A_PERSON = 20, 200
HOUR = 3600


def _keyed(purpose, text):
    return salted_hmac(f"projectzero.forms.{purpose}", text, algorithm="sha256").hexdigest()


def _signed(form_id, salt, challenge):
    return _keyed("proof", f"{form_id}:{salt}:{challenge}")


def _hash(salt, number):
    return hashlib.sha256(f"{salt}{number}".encode()).hexdigest()


def ask(form_id):
    salt = f"{secrets.token_hex(12)}.{int(time.time()) + SECONDS}."
    challenge = _hash(salt, secrets.randbelow(MOST + 1))
    return {"salt": salt, "challenge": challenge, "most": MOST, "signature": _signed(form_id, salt, challenge)}


def check(form_id, given):
    """The challenge that was solved, for `spend`. Refuses everything else."""
    try:
        salt, number, signature = given["salt"], given["number"], given["signature"]
        fits = isinstance(salt, str) and isinstance(signature, str) and type(number) is int and 0 <= number <= MOST
        ends = int(salt.split(".")[1]) if fits else 0
    except (KeyError, IndexError, TypeError, ValueError):
        raise refused() from None
    challenge = _hash(salt, number) if fits else ""
    if not fits or ends < time.time() or not constant_time_compare(signature, _signed(form_id, salt, challenge)):
        raise refused()
    return challenge


def spend(challenge):
    if not cache.add(f"pz:form-proof:{challenge}", 1, timeout=SECONDS):
        raise refused()


def refused():
    return Invalid("not_checked", message_key="forms.not_checked")


def count(form_id, address, person_id):
    """One more answer in this hour from this address or, once signed in, from this person."""
    who, most = (f"person:{person_id}", A_PERSON) if person_id else (_near(address), A_VISITOR)
    hour, second = divmod(int(time.time()), HOUR)
    key = f"pz:form-hour:{_keyed('hour', f'{form_id}:{hour}:{who}')}"
    # It ends with the hour on the clock. An hour from now would tell when the answer came.
    cache.add(key, 0, timeout=HOUR - second)
    if cache.incr(key) > most:
        raise PzError("too_many", 429, message_key="forms.too_many")


def _near(address):
    """One household has a whole network of the newer addresses."""
    try:
        found = ip_address(address)
    except ValueError:
        return "unknown"
    return str(ip_network(f"{found}/64", strict=False)) if found.version == 6 else str(found)
