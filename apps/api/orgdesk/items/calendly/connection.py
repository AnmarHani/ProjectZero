# SPDX-License-Identifier: AGPL-3.0-only

"""The one Calendly organization that this installation reads (design 11.12, "Who connects").

It is five keys in Plane's configuration table, written with `core.secrets`. The token is stored encrypted, is
deleted with the organization it belongs to (`secrets.DEPENDENT`), and goes nowhere but to Calendly.

    connection.connect(admin, token)   # checks the token with Calendly first
    connection.shown()                 # what the settings page shows, never the token
"""

import json

from django.db import transaction
from django.utils import timezone

from orgdesk.core import audit, i18n, secrets
from orgdesk.core.errors import Conflict, Invalid
from orgdesk.items.calendly import client, links
from orgdesk.items.calendly_models import CalendlyLink
from plane.license.models import InstanceConfiguration

TOKEN = "CALENDLY_TOKEN"
ORGANIZATION = "CALENDLY_ORGANIZATION"
ACCOUNT = "CALENDLY_ACCOUNT"
CONNECTED_AT = "CALENDLY_CONNECTED_AT"
STATUS = "CALENDLY_STATUS"

WINDOW_DAYS = 60
INTERVAL_MINUTES = 15
# What the reading writes into the status that the page may show. `told` is the reading's own business.
SHOWN_STATUS = ("state", "last_ok_at", "last_try_at", "failing_since", "problem", "counts")
# What a token needs, for a refusal that names no scope.
SCOPES = ("users:read", "event_types:read", "scheduled_events:read")

# IDs only (FR-33.11): the URI of the Calendly organization, never the name of the account.
audit.register_action("calendly.connected", "instance", keys=("calendly_organization",))
audit.register_action("calendly.disconnected", "instance", keys=("calendly_organization",))


def shown():
    """`{calendly: {state, account, connected_at, token_set, status, following}, window_days, interval_minutes}`."""
    token_set = secrets.is_set(TOKEN)
    status = _status() if token_set else {}
    if not token_set:
        state = "off"
    elif not secrets.get_value(TOKEN):
        state = "unreadable"
    elif status.get("state") in ("failing", "refused"):
        state = status["state"]
    else:
        state = "ok"
    return {
        "calendly": {
            "state": state,
            "account": secrets.get_value(ACCOUNT) if token_set else "",
            "connected_at": (secrets.get_value(CONNECTED_AT) or None) if token_set else None,
            "token_set": token_set,
            "status": {key: status[key] for key in SHOWN_STATUS if key in status},
            # The Meetings that follow Calendly are counted once the reading creates them (TK-236).
            "following": 0,
        },
        "window_days": WINDOW_DAYS,
        "interval_minutes": INTERVAL_MINUTES,
    }


def connect(actor, token):
    """Checks the token with Calendly and saves it. A new token of the same organization keeps the date of
    connecting; a token of another organization is refused until the first one is disconnected."""
    me = _checked(token)
    with transaction.atomic():
        stored = _locked_organization()
        if stored and stored != me["organization"]:
            raise Conflict("other_organization", message_key="calendly.other_organization")
        now = timezone.now().isoformat()
        secrets.write(
            {
                ORGANIZATION: me["organization"],
                TOKEN: token,
                ACCOUNT: me["name"],
                CONNECTED_AT: (stored and secrets.get_value(CONNECTED_AT)) or now,
                # A new token ends a refusal and a failure; when Calendly was last read stays.
                STATUS: json.dumps(_kept(_status()) if stored else {}),
            }
        )
        audit.record(
            "calendly.connected",
            actor=actor,
            before={"calendly_organization": stored} if stored else None,
            after={"calendly_organization": me["organization"]},
        )


def disconnect(actor):
    """Deletes the token, the other keys and every link in one transaction. Meetings already created stay in their
    projects, and the managers of those projects are told that no more arrive."""
    with transaction.atomic():
        stored = _locked_organization()
        if not stored and not secrets.is_set(TOKEN) and not CalendlyLink.objects.exists():
            return
        secrets.write({ORGANIZATION: "", ACCOUNT: "", CONNECTED_AT: "", STATUS: ""})
        # `DEPENDENT` deletes the token with the organization. This is for a token stored without one.
        InstanceConfiguration.objects.filter(key=TOKEN).exclude(value="").update(value="")
        links.remove_all(actor)
        audit.record("calendly.disconnected", actor=actor, before={"calendly_organization": stored or None})


def test(locale):
    """`{ok, account, problem, explanation, at}` for the saved token. Changes nothing."""
    at, account, scopes = timezone.now(), "", []
    token = secrets.get_value(TOKEN)
    if not secrets.is_set(TOKEN):
        problem = "not_connected"
    elif not token:
        problem = "unreadable"
    else:
        try:
            me = _ask(token)
        except client.CalendlyError as error:
            problem, scopes = error.code, error.scopes
        else:
            account = me["name"]
            problem = None if me["organization"] == secrets.get_value(ORGANIZATION) else "other_organization"
    return {
        "ok": problem is None,
        "account": account,
        "problem": problem,
        "explanation": explanation(problem, scopes, account, locale),
        "at": at,
    }


def explanation(problem, scopes=(), account="", locale=None):
    """The sentence of design-ui 8.24 for the result of a check."""
    if problem is None:
        return i18n.t("calendly.test_passed", locale, name=account)
    if problem == "scope_missing" and not scopes:
        return i18n.t("calendly.scope_missing_unnamed", locale, scopes=", ".join(SCOPES))
    return i18n.t(f"calendly.{problem}", locale, scopes=", ".join(scopes))


def _checked(token):
    """The account of a token that passed the three checks, or the refusal that the page explains."""
    try:
        return _ask(token)
    except client.CalendlyError as error:
        details = {"problem": error.code}
        if error.code == "scope_missing":
            details["scopes"] = ", ".join(error.scopes or SCOPES)
        key = "scope_missing_unnamed" if error.code == "scope_missing" and not error.scopes else error.code
        raise Invalid("calendly_check_failed", details, message_key=f"calendly.{key}") from None


def _ask(token):
    """`users/me`, then one event type and one meeting of the whole organization, which only an owner's or an
    admin's token may read."""
    with client.open(token) as calendly:
        me = calendly.me()
        calendly.can_read_event_types(me["organization"])
        calendly.can_read_events(me["organization"])
    return me


def _locked_organization():
    """The stored organization, with its row locked until the transaction ends."""
    row = InstanceConfiguration.objects.select_for_update().filter(key=ORGANIZATION).first()
    return (row.value or "") if row else ""


def _status():
    try:
        status = json.loads(secrets.get_value(STATUS) or "{}")
    except ValueError:
        return {}
    return status if isinstance(status, dict) else {}


def _kept(status):
    return {key: status[key] for key in ("last_ok_at", "counts") if key in status}
