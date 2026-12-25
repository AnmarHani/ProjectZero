# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Signing in at Google and Microsoft, so that a connection may act there for the person who signed in.

The organization registers an app of its own at each of them. The one at Google is the one people sign in with. A
sign-in belongs to the person who began it, works once and carries a proof (PKCE) that nobody else has."""

import base64
import hashlib
import json
import secrets
import time
from typing import Callable, NamedTuple
from urllib.parse import urlencode

from django.core.cache import cache
from django.utils import timezone

from projectzero.auto.flow import outside
from projectzero.auto.flow.steps import Failed
from projectzero.auto.flow_models import Connection
from projectzero.auto.registry import Bad
from projectzero.core import audit
from projectzero.core import secrets as stored
from projectzero.org import signin_settings
from plane.license.utils.encryption import decrypt_data, encrypt_data
from plane.utils.host import base_host

GOOGLE, MICROSOFT = "google", "microsoft"
# The same app at Google, asked only for reading forms. Steps of automations cannot use it.
GOOGLE_FORMS = "google_forms"
MICROSOFT_KEYS = {
    "client_id": "MICROSOFT_CLIENT_ID",
    "tenant": "MICROSOFT_TENANT",
    "client_secret": "MICROSOFT_CLIENT_SECRET",
}
# Everybody with an account of an organization at Microsoft.
ANY_TENANT = "organizations"
SECONDS_TO_FINISH = 600
OVER = "sign_in_over"

audit.register_action(
    "automation.apps_changed", "instance", keys=("keys", MICROSOFT_KEYS["client_id"], MICROSOFT_KEYS["tenant"])
)


class Provider(NamedTuple):
    # `client()` gives the ID and the secret of the organization's app.
    client: Callable
    # `address("authorize" | "token")`
    address: Callable
    scopes: tuple
    more: dict
    # The servers that get the token.
    hosts: tuple
    # Answers to everybody who is signed in, for a check.
    who: str
    # The last part of the address that people come back to.
    returns_to: str


def _microsoft_client():
    return stored.get_value(MICROSOFT_KEYS["client_id"]), stored.get_value(MICROSOFT_KEYS["client_secret"])


def _microsoft_address(what):
    tenant = stored.get_value(MICROSOFT_KEYS["tenant"]) or ANY_TENANT
    return f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/{what}"


_google = Provider(
    client=signin_settings.google_client,
    address={
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
    }.get,
    scopes=(
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/calendar.events",
    ),
    # Without these, Google gives no refresh token the second time.
    more={"access_type": "offline", "prompt": "consent"},
    hosts=("sheets.googleapis.com", "www.googleapis.com"),
    who="https://www.googleapis.com/oauth2/v3/userinfo",
    returns_to=GOOGLE,
)
PROVIDERS = {
    GOOGLE: _google,
    GOOGLE_FORMS: _google._replace(
        scopes=(
            "https://www.googleapis.com/auth/forms.body.readonly",
            "https://www.googleapis.com/auth/forms.responses.readonly",
        ),
        hosts=("forms.googleapis.com",),
    ),
    MICROSOFT: Provider(
        client=_microsoft_client,
        address=_microsoft_address,
        scopes=("Files.ReadWrite.All", "Calendars.ReadWrite"),
        more={"prompt": "select_account"},
        hosts=("graph.microsoft.com",),
        who="https://graph.microsoft.com/oidc/userinfo",
        returns_to=MICROSOFT,
    ),
}


def callback_address(kind):
    return f"{base_host(None, is_app=True)}/api/pz/automation/connections/callback/{PROVIDERS[kind].returns_to}/"


def missing(kind):
    """Why nobody can sign in there yet, or None."""
    return None if all(PROVIDERS[kind].client()) else "sign_in_not_set_up"


def apps():
    """What an admin sees of the apps. The secrets are never shown."""

    def shown(kind, **more):
        client_id, secret = PROVIDERS[kind].client()
        told = {"client_id": client_id, "secret_set": bool(secret), "callback_address": callback_address(kind)}
        return {**told, **more, "ready": not missing(kind)}

    return {
        GOOGLE: shown(GOOGLE),
        MICROSOFT: shown(MICROSOFT, tenant=stored.get_value(MICROSOFT_KEYS["tenant"]) or ANY_TENANT),
    }


def save_app(user, given):
    """The app at Microsoft. What is left out stays, and another ID or tenant deletes the secret."""
    values = {MICROSOFT_KEYS[key]: value for key, value in given.items()}
    stored.set_values(user, values, action="automation.apps_changed")


def _kept_as(state):
    return f"pz:auto:sign-in:{hashlib.sha256(state.encode()).hexdigest()}"


def start(user, row):
    """The address at Google or Microsoft where the person signs in."""
    provider = PROVIDERS[row.kind]
    if why := missing(row.kind):
        raise Bad(why)
    state, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    begun = {"user": str(user.id), "connection": str(row.id), "kind": row.kind, "proof": proof}
    cache.set(_kept_as(state), begun, SECONDS_TO_FINISH)
    asked = {
        "client_id": provider.client()[0],
        "response_type": "code",
        "redirect_uri": callback_address(row.kind),
        "scope": " ".join(
            ("openid", "email", *(["offline_access"] if row.kind == MICROSOFT else []), *provider.scopes)
        ),
        "state": state,
        "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).decode().rstrip("="),
        "code_challenge_method": "S256",
        **provider.more,
    }
    return f"{provider.address('authorize')}?{urlencode(asked)}"


def begun_by(user, came_to, state):
    """What this person began, once. None when it is not theirs, too old or used."""
    key = _kept_as(state)
    begun = cache.get(key)
    if not begun or (begun["user"], PROVIDERS[begun["kind"]].returns_to) != (str(user.id), came_to):
        return None
    # Two calls can read it at the same time, but only one of them deletes it.
    return begun if cache.delete(key) else None


def trade(kind, code, proof):
    """`(secret, account)` for the code that somebody came back with. `Failed` when it gives no lasting right."""
    if not code:
        raise Failed("sign_in_refused")
    asked = {"grant_type": "authorization_code", "code": code, "code_verifier": proof}
    try:
        told = _tokens(kind, {**asked, "redirect_uri": callback_address(kind)})
    except Failed as failed:
        raise Failed(OVER) if failed.code == "connection_needs_sign_in" else failed
    # Whoever signs in can take back single rights before they agree.
    given = str(told.get("scope", "")).split()
    if not all(any(each.endswith(scope) for each in given) for scope in PROVIDERS[kind].scopes):
        raise Failed("sign_in_rights_missing")
    if not told.get("refresh_token"):
        raise Failed("sign_in_incomplete")
    return _kept(told), _account(told)


def _tokens(kind, asked):
    provider = PROVIDERS[kind]
    client_id, client_secret = provider.client()
    body = urlencode({**asked, "client_id": client_id, "client_secret": client_secret}).encode()
    form = {"content-type": "application/x-www-form-urlencoded", "accept": "application/json"}
    answer = outside.call("POST", provider.address("token"), headers=form, data=body)
    told = answer.data if isinstance(answer.data, dict) else {}
    if answer.status < 400 and told.get("access_token"):
        return told
    match told.get("error"):
        case "invalid_grant" | "interaction_required" | "consent_required":
            raise Failed("connection_needs_sign_in")
        case "invalid_client" | "unauthorized_client":
            raise Failed("app_refused")
    raise Failed("answered_error", str(answer.status))


def _kept(told, refresh=None):
    seconds = told.get("expires_in")
    until = time.time() + (seconds if isinstance(seconds, int) else 0)
    return json.dumps({"access": told["access_token"], "refresh": told.get("refresh_token") or refresh, "until": until})


def _account(told):
    """Who signed in. The token comes from the provider itself, so its signature says nothing new."""
    try:
        part = told["id_token"].split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return str(claims.get("email") or claims.get("preferred_username") or "")
    except (KeyError, IndexError, AttributeError, ValueError):
        return ""


def token(row):
    """One that still works for a minute."""
    try:
        kept = json.loads(decrypt_data(row.secret))
    except ValueError:
        raise Failed("connection_needs_sign_in") from None
    if kept["until"] - time.time() > 60:
        return kept["access"]
    # Whoever signed in again in the meantime has a newer secret, which stays.
    same = Connection.objects.filter(id=row.id, secret=row.secret)
    try:
        told = _tokens(row.kind, {"grant_type": "refresh_token", "refresh_token": kept["refresh"]})
    except Failed as failed:
        if failed.code == "connection_needs_sign_in":
            same.update(state=Connection.State.NEEDS_SIGN_IN, problem=failed.code, checked_at=timezone.now())
        raise
    same.update(secret=encrypt_data(_kept(told, kept["refresh"])))
    return told["access_token"]
