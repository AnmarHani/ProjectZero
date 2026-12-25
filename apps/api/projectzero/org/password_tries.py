# SPDX-License-Identifier: AGPL-3.0-only

"""Counts the wrong passwords of each account and of each network address, beside Plane's limit for all sign-ins of an
address, which a whole office shares.

A browser that signed in to the account before counts for itself, so nobody can lock a colleague out.
"""

import secrets

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils.crypto import salted_hmac

from plane.authentication.adapter.error import AUTHENTICATION_ERROR_CODES, AuthenticationException
from plane.settings.redis import redis_instance

MOST, MOST_OF_AN_ADDRESS, WITHIN = 10, 50, 15 * 60
KNOWN_FOR = 365 * 24 * 60 * 60
SALT = "projectzero.known_browser"


def is_right(request, user, email, password):
    """Whether this is the password of `user`, who is None for an address without an account. After too many wrong
    ones nobody looks at it any more, and the answer is that of the limit for each network address."""
    limits, count = _limits(request, user, email), redis_instance().pipeline()
    # Counted before the look, so that many at once are not more than the limit.
    for key in limits:
        count.set(key, 0, ex=WITHIN, nx=True).incr(key)
    if any(tries > most for tries, most in zip(count.execute()[1::2], limits.values())):
        _take_back(limits)
        raise _error("RATE_LIMIT_EXCEEDED")
    if user is None:
        make_password(password)  # takes as long as a look at a wrong password
        return False
    if not user.check_password(password):
        return False
    _take_back(limits)
    return True


def check(request, user, email, password):
    """For the sign-in form of the app, which answers the same for a wrong password and an unknown address."""
    if not is_right(request, user, email, password):
        raise _error("AUTHENTICATION_FAILED_SIGN_IN", email=email)
    return True


def remember(request, response):
    """Give the browser that just signed in the cookie that `_known` looks for."""
    user = getattr(request, "pz_signed_in", None)
    if user and not _known(request, user):
        response.set_signed_cookie(
            _cookie(user),
            secrets.token_urlsafe(12),
            salt=SALT,
            max_age=KNOWN_FOR,
            httponly=True,
            secure=settings.SESSION_COOKIE_SECURE,
            samesite="Lax",
        )


@receiver(user_logged_in, dispatch_uid="pz_password_tries")
def _signed_in(sender, request, user, **kwargs):
    getattr(request, "_request", request).pz_signed_in = user


def _limits(request, user, email):
    """{key of a counter: the most it may count}"""
    if user and (known := _known(request, user)):
        return {_key(f"{user.id} {known}"): MOST}
    return {_key(str(user.id) if user else email): MOST, _key(request.pz_client_ip): MOST_OF_AN_ADDRESS}


def _take_back(limits):
    valkey = redis_instance()
    for key in limits:
        if valkey.decr(key) < 0:  # it ran out meanwhile
            valkey.delete(key)


def _key(who):
    return f"pz:password-tries:{_digest(who)}"


def _known(request, user):
    return request.get_signed_cookie(_cookie(user), "", salt=SALT, max_age=KNOWN_FOR)


def _cookie(user):
    return f"pz_known_{_digest(str(user.id))[:16]}"


def _digest(text):
    return salted_hmac("projectzero.password_tries", text, algorithm="sha256").hexdigest()


def _error(name, **payload):
    return AuthenticationException(AUTHENTICATION_ERROR_CODES[name], name, payload)
