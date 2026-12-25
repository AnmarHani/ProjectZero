# SPDX-License-Identifier: AGPL-3.0-only

"""The one Calendly organization that this installation reads ("Who connects").

It is five keys in Plane's configuration table, written with `core.secrets`. The token is stored encrypted, is
deleted with the organization it belongs to (`secrets.DEPENDENT`), and goes nowhere but to Calendly.

    connection.connect(admin, token)   # checks the token with Calendly first
    connection.shown()                 # what the settings page shows, never the token
"""

import json
from datetime import datetime, timedelta
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from projectzero.core import audit, i18n, notify, permissions, secrets
from projectzero.core.errors import Conflict, Invalid
from projectzero.items.calendly import client, links
from projectzero.items.calendly_models import CalendlyLink
from projectzero.items.meeting_models import Meeting
from projectzero.org import access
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
# Who manages Meetings is told once when the token is refused, and once when Calendly has not
# answered for this long. `told` in the status keeps it at once, until a good reading.
REFUSED, FAILING = "meetings.calendly_refused", "meetings.calendly_failing"
TELL_AFTER = timedelta(hours=1)
notify.register_kind(REFUSED, about_item=False, needs_action=True)
notify.register_kind(FAILING, about_item=False, needs_action=True)

SCOPES = ("users:read", "event_types:read", "scheduled_events:read")

# IDs only: the URI of the Calendly organization, never the name of the account.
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
            "following": following(),
        },
        "window_days": WINDOW_DAYS,
        "interval_minutes": INTERVAL_MINUTES,
    }


def is_connected():
    """Whether an organization is connected. Its Meetings follow Calendly also while it fails or refuses."""
    return bool(secrets.get_value(ORGANIZATION))


def status():
    """What the last reading wrote, `told` included."""
    return _status() if secrets.is_set(TOKEN) else {}


def following():
    """How many Meetings follow Calendly: made by the reading, of a linked event type, and not deleted."""
    if not is_connected():
        return 0
    rows = Meeting.objects.filter(source_type__in=links.saved().keys(), issue__isnull=False, issue__deleted_at=None)
    return rows.exclude(source_event=None).count()


@transaction.atomic
def for_read(*, scheduled=True):
    """Take a consistent snapshot, releasing the organization lock before any HTTP request."""
    organization = _locked_organization()
    if not organization:
        return None
    token = secrets.get_value(TOKEN)
    found = _status()
    if not token or (scheduled and found.get("state") == "refused"):
        return None
    return token, organization, found.get("generation")


def current(generation):
    """Serialize a write with token replacement and disconnect. Legacy credentials have no generation."""
    return bool(_locked_organization()) and _status().get("generation") == generation


def record_reading(at, *, generation, problem=None, counts=None):
    """What a reading found. `token_refused` stops the reading until a new token is saved; any other problem is a
    failure since the first one. A good reading ends both. Nothing is written once the connection is gone."""
    with transaction.atomic():
        if not current(generation):
            return
        found = _status() | {"last_try_at": at.isoformat()}
        if problem is None:
            for key in ("failing_since", "problem", "told"):
                found.pop(key, None)
            found |= {"state": "ok", "last_ok_at": at.isoformat(), "counts": counts or {}}
        elif problem == "token_refused":
            found |= {"state": "refused", "problem": problem}
            found.pop("failing_since", None)
            _tell_once(found, REFUSED)
        else:
            since = found.get("failing_since") or at.isoformat()
            found |= {"state": "failing", "problem": problem, "failing_since": since}
            if at - datetime.fromisoformat(since) >= TELL_AFTER:
                _tell_once(found, FAILING)
        secrets.write({STATUS: json.dumps(found)})


def _tell_once(found, kind):
    """One notice of this kind until a good reading or a new token. Its text names no account and no meeting."""
    if found.get("told") == kind:
        return
    found["told"] = kind
    name = kind.removeprefix("meetings.calendly_")
    notify.send(
        kind,
        access.holders(permissions.ORG_MEETINGS_MANAGE, {permissions.ORGANIZATION: True}),
        place={permissions.ORGANIZATION: True},
        title_key=f"calendly.{name}_title",
        text_key=f"calendly.{name}_text",
        open={"type": "settings", "page": "connected-apps/calendly"},
    )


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
                STATUS: json.dumps((_kept(_status()) if stored else {}) | {"generation": uuid4().hex}),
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
    """The sentence that tells the result of a check."""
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
