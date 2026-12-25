# SPDX-License-Identifier: AGPL-3.0-only

"""The second factor of the console's account: a code that changes every 30 seconds (RFC 6238), or a recovery code.

An account without a factor signs in with its password alone, until `pz_emergency_account` was run for it.
"""

import hmac
import secrets
import struct
from base64 import b32decode, b32encode
from hashlib import sha256
from urllib.parse import quote, urlencode

from django.db import transaction
from django.utils import timezone

from projectzero.core import audit, branding
from projectzero.org.models import Totp
from plane.license.utils.encryption import decrypt_data, encrypt_data
from plane.settings.redis import redis_instance

DIGITS, SECONDS = 6, 30
RECOVERY_CODES = 10

# So many wrong codes within these seconds lock the account for those.
WRONG, WITHIN, LOCKED_FOR = 5, 600, 900

CODE_REQUIRED, CODE_INVALID, ACCOUNT_LOCKED = "CODE_REQUIRED", "CODE_INVALID", "ACCOUNT_LOCKED"
RECOVERY_CODE = "recovery_code"

# In the session of the console: the factor that opened it.
OPENED_WITH = "pz_console_factor"

FACTOR_SET = "emergency_signin.factor_set"
audit.register_action(FACTOR_SET, "person")


def code_at(key, step):
    digest = hmac.digest(key, struct.pack(">Q", step), "sha1")
    start = digest[-1] & 15
    number = int.from_bytes(digest[start : start + 4]) & 0x7FFFFFFF
    return f"{number % 10**DIGITS:0{DIGITS}}"


@transaction.atomic
def enrol(user, actor=None):
    """Give the account a new factor. Returns what can be shown only now: the address for an authenticator app, and the
    recovery codes."""
    secret = b32encode(secrets.token_bytes(20)).decode()
    codes = [b32encode(secrets.token_bytes(10)).decode() for _ in range(RECOVERY_CODES)]
    encrypted = encrypt_data(secret)
    if not encrypted:  # Plane hides the error
        raise RuntimeError("The secret could not be encrypted")
    Totp.objects.update_or_create(
        user=user,
        defaults={
            "secret_encrypted": encrypted,
            "confirmed_at": timezone.now(),
            "recovery_hashes": [_hash(code) for code in codes],
            "last_step": 0,
        },
    )
    audit.record(FACTOR_SET, actor=actor, target_id=user.id)
    redis_instance().delete(_wrong(user), _locked(user))
    issuer = branding.current().product_name
    settings = {"secret": secret, "issuer": issuer, "algorithm": "SHA1", "digits": DIGITS, "period": SECONDS}
    address = f"otpauth://totp/{quote(issuer)}:{quote(user.email)}?{urlencode(settings, quote_via=quote)}"
    return address, ["-".join(code[i : i + 4] for i in range(0, len(code), 4)) for code in codes]


def check(user, code):
    """Use a code. Returns what is wrong with it, `RECOVERY_CODE` when it was one of those, or None.

    Attempts for an account take turns. So a code works once, and nobody tries more codes by sending them together.
    """
    code = code.replace(" ", "").replace("-", "").upper()
    with transaction.atomic():
        factor = Totp.objects.select_for_update().filter(user=user).first()
        if factor is None:
            return None
        valkey = redis_instance()
        if valkey.exists(_locked(user)):
            return ACCOUNT_LOCKED
        if not code:
            return CODE_REQUIRED
        if _use_code(factor, code):
            return None
        if _use_recovery_code(factor, code):
            return RECOVERY_CODE
        _count(valkey, user)
        return CODE_INVALID


def _use_code(factor, code):
    key = b32decode(decrypt_data(factor.secret_encrypted))
    if not key:  # it was encrypted with another SECRET_KEY, and anybody can work out the codes of an empty key
        return False
    now = int(timezone.now().timestamp()) // SECONDS
    for step in (now - 1, now, now + 1):
        if step > factor.last_step and hmac.compare_digest(code_at(key, step).encode(), code.encode()):
            factor.last_step = step
            factor.save(update_fields=["last_step", "updated_at"])
            return True
    return False


def _use_recovery_code(factor, code):
    hashed = _hash(code)
    left = [each for each in factor.recovery_hashes if not hmac.compare_digest(each, hashed)]
    if len(left) == len(factor.recovery_hashes):
        return False
    factor.recovery_hashes = left
    factor.save(update_fields=["recovery_hashes", "updated_at"])
    return True


def _hash(code):
    """The codes are random and long, so a slow hash would add nothing."""
    return sha256(code.encode()).hexdigest()


def _count(valkey, user):
    now, key = timezone.now().timestamp(), _wrong(user)
    valkey.lpush(key, now)
    valkey.ltrim(key, 0, WRONG - 1)
    valkey.expire(key, WITHIN)
    oldest = valkey.lindex(key, WRONG - 1)
    if oldest and now - float(oldest) < WITHIN:
        valkey.set(_locked(user), 1, ex=LOCKED_FOR)
        valkey.delete(key)


def _wrong(user):
    return f"pz:console:wrong:{user.id}"


def _locked(user):
    return f"pz:console:locked:{user.id}"


def open_session(request):
    """Note in the session that has just begun which factor opened it."""
    factor = Totp.objects.filter(user=request.user).first()
    if factor:
        request.session[OPENED_WITH] = factor.confirmed_at.isoformat()


def opened(request):
    """Whether this session may use the console as far as the factor goes. The one from the ordinary sign-in page may
    not: it is kept in the same table, and nobody asked for a code there."""
    factor = Totp.objects.filter(user=request.user.id).first()
    return factor is None or request.session.get(OPENED_WITH) == factor.confirmed_at.isoformat()
