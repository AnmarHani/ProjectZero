# SPDX-License-Identifier: AGPL-3.0-only

"""Accepts access tokens, and marks every request with how its person signed in."""

import logging
from datetime import timedelta
from time import time

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.utils import timezone
from redis.exceptions import RedisError

from projectzero.core import by_token
from projectzero.core.errors import NotFound, PzError, Refused, error_response
from projectzero.core.models import OrgSettings
from projectzero.org.connect import finding
from projectzero.org.models import Token, TokenSecret
from projectzero.org.tokens import addresses, areas, secret, v1
from projectzero.org.tokens.service import LIVE, state_of
from projectzero.org.workspace import the_workspace

logger = logging.getLogger("projectzero.tokens")


class TokenMiddleware:
    """`/api/v1/` and `/api/mcp` open to tokens only, and a token opens nothing else.

    With a token the session is neither read nor written, whoever it belongs to. Every token that does not count gets
    the same answer, so that nobody learns whether it ever did.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        kind, _, text = request.headers.get("Authorization", "").partition(" ")
        given = text.strip() if kind.lower() == "bearer" else ""
        for_agents = finding.is_resource(request.path_info)
        for_programs = for_agents or request.path_info.startswith("/" + v1.PREFIX)
        if not for_programs and not given.startswith(secret.MARK):
            request.pz_signed_in_by = by_token.SESSION
            return self.get_response(request)

        _forget_the_session(request)
        known = _known(given)
        try:
            if for_agents:
                _check_origin(request)
            token = _accepted(known, given, request.path_info)
            _sign_in(request, token.account)
            count(token.id)
            _remember_use(token)
            if not for_programs:
                raise Refused("token_only_v1", message_key="tokens.only_v1")
            if for_agents:
                _lead_to_agents(request)
            else:
                _lead_inside(request)
        except PzError as error:
            _log_refusal(request, error, known and known.token_id)
            # What ends in a slash is never sent on to the same address with one.
            request.path_info = "/"
            return error_response(error, request)
        with by_token.use(_used(token)):
            return self.get_response(request)


def check(request, route):
    """What the gate asks for a request with a token, once Django has found the view."""
    used = by_token.current()
    try:
        _check(request, route, used)
    except PzError as error:
        _log_refusal(request, error, used and used.id)
        raise


def _check(request, route, used):
    row = v1.row_of(route, request.method)
    if used is None or used.user_id != request.user.id:
        raise NotFound()
    if route == v1.MCP:
        return
    if row is None:
        raise NotFound()
    areas.require(row.areas, row.level)
    if used.places is not None and not row.limited:
        raise Refused("closed_to_limited", message_key="tokens.closed_to_limited")


def _check_origin(request):
    """Only a browser sends it. A page from elsewhere must not reach a server inside the network through one, not even
    under a name that leads there."""
    origin = request.headers.get("Origin")
    if origin is not None and origin.lower() not in {each.lower() for each in settings.CORS_ALLOWED_ORIGINS}:
        raise Refused("origin_not_allowed", message_key="tokens.origin_not_allowed")


def _forget_the_session(request):
    # Without the attribute Plane's session middleware sets no cookie and deletes none.
    del request.session
    _sign_in(request, AnonymousUser())


def _sign_in(request, user):
    async def auser():
        return user

    request.user, request.auser = user, auser
    request.pz_signed_in_by = by_token.TOKEN
    # The check is against a browser that sends its cookie along. Nothing sends a token by itself.
    request._dont_enforce_csrf_checks = True


def _log_refusal(request, error, token_id):
    """One line, for whoever looks for programs that try what they may not. Never with what was sent as a token."""
    # A request made without the middleware, as in a test of a single view, has no address.
    ip = getattr(request, "pz_client_ip", None)
    logger.info("Refused a call with a token: %s, from %s, token %s", error.code, ip, token_id or "unknown")


def _known(text):
    """The secret, also one that opens nothing any more."""
    if secret.is_well_formed(text):
        found = TokenSecret.objects.filter(digest=secret.digest(text), renews=False)
        return found.select_related("token__account__profile").first()


def _accepted(known, given, path):
    if known and (known.ends_at is None or known.ends_at > timezone.now()):
        token = known.token
        # A program that was let in by signing in got its access for the address for agents, and for no other.
        is_meant = not token.program or finding.is_resource(path)
        counts = is_meant and token.account.is_active and state_of(token, OrgSettings.get()) == LIVE
        if counts and _mark_used(known):
            return token
    challenge = {"WWW-Authenticate": finding.challenge(path, bool(given))}
    raise PzError("token_not_accepted", 401, message_key="tokens.not_accepted", headers=challenge)


def _mark_used(known):
    """The first use of what a connection got is written down, because a renewal can be repeated only before it.
    False if such a repeat has replaced it in the meantime."""
    if not known.token.program or known.used_at:
        return True
    return bool(TokenSecret.objects.filter(id=known.id).update(used_at=timezone.now()))


def count(token_id):
    """One more call of this token, which refuses the one that is too many."""
    limit, now = settings.PZ_TOKEN_CALLS_PER_MINUTE, int(time())
    key = f"pz:token_calls:{token_id}:{now // 60}"
    try:
        cache.add(key, 0, timeout=120)
        calls = cache.incr(key)
    except (RedisError, OSError, ValueError):
        # A limit is no reason to answer nobody.
        logger.warning("The calls of a token could not be counted")
        return
    if calls > limit:
        seconds = 60 - now % 60
        raise PzError(
            "too_many_calls",
            429,
            {"limit": limit, "seconds": seconds},
            message_key="tokens.too_many",
            headers={"Retry-After": str(seconds)},
        )


def _lead_inside(request):
    paths = {} if addresses.is_ambiguous(request) else addresses.find(request.path_info, the_workspace().slug)
    if not paths:
        raise NotFound()
    path = paths.get("GET" if request.method == "HEAD" else request.method)
    if path is None:
        raise _other_method(request, paths)
    request.pz_public_path = request.get_full_path()  # for the log
    request.path = request.path_info = path


def _lead_to_agents(request):
    if request.method != "POST":
        raise _other_method(request, ["POST"])
    # Without the slash too, as clients send it. Django would answer that with another address.
    request.path = request.path_info = "/" + v1.MCP


def _other_method(request, methods):
    allowed = ", ".join(sorted(methods))
    return PzError(
        "method_not_allowed",
        405,
        {"method": request.method, "allowed": allowed},
        message_key="tokens.method_not_allowed",
        headers={"Allow": allowed},
    )


def _remember_use(token):
    now = timezone.now()
    if token.last_used_at is None or token.last_used_at < now - timedelta(minutes=1):
        Token.objects.filter(id=token.id).update(last_used_at=now)


def _used(token):
    places = token.places
    return by_token.Used(token.id, token.name, token.account_id, token.areas, places and tuple(places))
