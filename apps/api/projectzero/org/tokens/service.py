# SPDX-License-Identifier: AGPL-3.0-only

"""Making, changing, rotating and revoking access tokens, and what the organization allows people with them.

A token of a person never gives more than the person has. Each call checks that it still counts, so an end, a
revocation and the switch of the organization hold at once.

The tokens of a service account are the same, and somebody else, `by`, sees to them. `projectzero.org.service_accounts`
asks who may. The switch is about people and leaves them alone.

A connection is a token too: that of a program which its person let in by signing in (`projectzero.org.connect`). It has
a `program`, and nobody ever sees its secrets, because they change by themselves.
"""

from collections import defaultdict
from datetime import timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from projectzero.core import audit, notify
from projectzero.core.audit_models import AuditEntry
from projectzero.core.by_token import WRITE
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPARTMENT, PROJECT
from projectzero.org import people, tree
from projectzero.org.models import Token, TokenSecret
from projectzero.org.tokens import areas as token_areas
from projectzero.org.tokens import secret

NOW, IN_A_DAY = "now", "in_a_day"
OVERLAP = timedelta(days=1)
LIVE, PAUSED, ENDED, REVOKED = "live", "paused", "ended", "revoked"
MADE = "token.made"

# How a connection ended when nobody revoked it.
BY_PROGRAM, MISUSED = "ended_by_program", "used_twice"

_KEYS = ("name", "person", "program", "areas", "places", "expires_at", "old_ends_at", "because")
for _action in ("allowed", "made", "changed", "rotated", "revoked"):
    audit.register_action(f"token.{_action}", "token", keys=_KEYS)
audit.register_action(
    "token.settings_changed", "organization", keys=("personal_tokens", "personal_token_days", "agent_sign_in")
)
notify.register_kind(MADE, about_item=False)

_lasting = {}
_tell_of_bot = None


def register_lasting(target_type, fn):
    """`fn(user_id, entries)` gives the ID and the name of what goes on when the token of this person is over. The
    entries of the log are those that the token wrote about this type of target."""
    _lasting[target_type] = fn


def tell_of_bots_with(fn):
    """`fn(what, token, actor, why)` tells somebody of a token whose account reads no notices. `why` is the reason of an
    actor who can now read what the account has sent and owns."""
    global _tell_of_bot
    _tell_of_bot = fn


def agents_may_sign_in(settings):
    """What a program gets this way is worth a personal token, so it needs those to be allowed."""
    return settings.personal_tokens and settings.agent_sign_in


def state_of(token, settings):
    if token.revoked_at:
        return REVOKED
    if token.expires_at and token.expires_at <= timezone.now():
        return ENDED
    if token.account.is_bot:
        return LIVE if token.account.is_active else PAUSED
    is_on = agents_may_sign_in(settings) if token.program else settings.personal_tokens
    return LIVE if is_on else PAUSED


def make(user, *, name, areas, places, expires_at, by=None, why=""):
    """The token and its secret, which nobody can see again."""
    with transaction.atomic():
        token = _make(user, name=name, areas=areas, places=places, expires_at=expires_at, made_by=by or user)
        text = new_secret(token)
        _tell("made", token, by, why)
    return token, text


def _make(user, *, places, expires_at, program=None, **values):
    settings = _settings()
    # Whoever deactivates the person at the same moment waits, and revokes this one too.
    if not people.with_service_accounts().select_for_update().filter(id=user.id).exists():
        raise Refused()
    _allowed(settings, user, expires_at, is_program=bool(program))
    token = Token.objects.create(
        account=user, places=_checked(user, places), expires_at=expires_at, program=program, **values
    )
    _log("made", token.made_by, token, after=_about(token))
    return token


def places_for_program(user, places, expires_at):
    """The places as they are stored, if this person may let a program in there until then."""
    _allowed(OrgSettings.get(), user, expires_at, is_program=True)
    return _checked(user, places)


def log_consent(code):
    """What the person allowed, with the address of their browser. The entry about the connection itself has that of the
    program, which fetches it later."""
    _log("allowed", code.account, code, after=_about(code))


def connect(code):
    """The connection that a person allowed with this code, still without a secret. It takes the ID of the code, so that
    the log tells both as one story."""
    places = code.places and [{kind: UUID(id) for kind, id in place.items()} for place in code.places]
    with transaction.atomic():
        token = _make(
            code.account,
            id=code.id,
            name=code.name,
            areas=code.areas,
            places=places,
            expires_at=code.expires_at,
            program=code.program,
            made_by=code.account,
        )
        _tell("connected", token, None)
    return token


def locked(token_id):
    return Token.objects.select_for_update(of=("self",)).select_related("account").filter(id=token_id).first()


def end_by_program(token_id):
    """The program itself is done with it. Its person did nothing, so the log names no one."""
    if token := _open(token_id):
        _revoke(token, None, because=BY_PROGRAM)


def end_misused(token_id):
    """Somebody has a copy of one of its secrets. The person is told."""
    if token := _open(token_id):
        _revoke(token, None, because=MISUSED)
        _tell("misused", token, None)


def _open(token_id):
    return Token.objects.select_for_update().filter(id=token_id, revoked_at=None).first()


def change(user, token_id, values, by=None, why=""):
    """The name, the areas and the places. What is left out stays as it is."""
    with transaction.atomic():
        token = _own(user, token_id)
        if "places" in values:
            values["places"] = _checked(user, values["places"], token.places)
        more = has_more(token, **values)
        before = {key: value for key, value in _about(token).items() if key in values}
        for key, value in values.items():
            setattr(token, key, value)
        after = {key: value for key, value in _about(token).items() if key in values}
        if before != after:
            token.save()
            _log("changed", by or user, token, before=before, after=_named(token) | after)
        if more:
            _tell("more", token, by, why)
    return token


def has_more(token, areas=None, places=(), **_):
    """Whether it may do something with these values that it could not do before."""
    more_areas = any(token.areas.get(area) not in (level, WRITE) for area, level in (areas or {}).items())
    if token.places is None:
        return more_areas
    return more_areas or places is None or any(_stored(place) not in token.places for place in places)


def rotate(user, token_id, *, old_ends, expires_at, by=None, why=""):
    """A new secret with a new end. The one before stops now or in a day, and never later than it would have."""
    with transaction.atomic():
        settings = _settings()
        token = _own(user, token_id)
        if token.program:
            raise NotFound()  # its secrets are its own business
        _allowed(settings, user, expires_at)
        ends_at = timezone.now() + (OVERLAP if old_ends == IN_A_DAY else timedelta())
        if token.expires_at:
            ends_at = min(ends_at, token.expires_at)
        token.secrets.filter(Q(ends_at=None) | Q(ends_at__gt=ends_at)).update(ends_at=ends_at)
        before, token.expires_at = {"expires_at": token.expires_at}, expires_at
        token.save()
        text = new_secret(token)
        _log(
            "rotated",
            by or user,
            token,
            before=before,
            after=_named(token) | {"expires_at": expires_at, "old_ends_at": ends_at},
        )
        _tell("rotated", token, by, why)
    return token, text


def revoke(user, token_id, by=None):
    """One of their own. Gives the token and what it has set up that goes on."""
    with transaction.atomic():
        token = _own(user, token_id)
        _revoke(token, by or user)
    return token, _goes_on(token)


def revoke_any(actor, token_id):
    with transaction.atomic():
        token = _open(token_id)
        if token is None:
            raise NotFound()
        _revoke(token, actor)
    return token


def revoke_all(account, actor):
    """When the account is closed. Opening it again does not bring them back."""
    for token in Token.objects.select_for_update().filter(account=account, revoked_at=None):
        _revoke(token, actor)


def save_settings(actor, *, on, days, confirm, agents=None):
    """Refuse without `confirm` what would stop or shorten tokens that people work with, and say how many.

    "Off" pauses them until it is on again. A shorter lifetime counts from when the present secret was made. `agents` is
    whether programs may be let in by signing in, and None leaves that as it is.
    """
    with transaction.atomic():
        settings = _settings()
        after = {
            "personal_tokens": on,
            "personal_token_days": days,
            "agent_sign_in": settings.agent_sign_in if agents is None else agents,
        }
        before = {key: getattr(settings, key) for key in after}
        if before == after:
            return settings
        were_on, agents_were_on = settings.personal_tokens, agents_may_sign_in(settings)
        for key, value in after.items():
            setattr(settings, key, value)
        in_use = Token.objects.not_over().filter(Q(account__is_bot=True) | Q(account__is_active=True))
        personal = in_use.filter(account__is_bot=False)
        by_hand, connections = (personal.filter(program__isnull=empty).count() for empty in (True, False))
        shorter = _shortened(in_use, days) if days else []
        now = timezone.now()
        counts = {
            "paused": by_hand * (were_on and not on)
            + connections * (agents_were_on and not agents_may_sign_in(settings)),
            "shortened": sum(token.expires_at > now for token in shorter),
            "ended": sum(token.expires_at <= now for token in shorter),
        }
        if any(counts.values()) and not confirm:
            raise Conflict("tokens_affected", counts, message_key="tokens.affected")
        Token.objects.bulk_update(shorter, ["expires_at"])
        settings.save(update_fields=[*after, "updated_at"])
        audit.record("token.settings_changed", actor=actor, target_id=settings.id, before=before, after=after)
    return settings


def _settings():
    """Locked, so that a token made at the same moment follows the new settings."""
    return OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)


def _allowed(settings, account, expires_at, is_program=False):
    if is_program and not agents_may_sign_in(settings):
        raise Refused("connect_off", message_key="connect.off")
    if not settings.personal_tokens and not account.is_bot:
        raise Refused("tokens_off", message_key="tokens.off")
    now, days = timezone.now(), settings.personal_token_days
    if expires_at and expires_at <= now:
        raise Invalid("token_end_passed", message_key="tokens.end_passed")
    # The hour of grace is for whoever chooses the last day that the screen offers.
    if days and (expires_at is None or expires_at > now + timedelta(days=days, hours=1)):
        raise Invalid("token_too_long", {"days": days}, message_key="tokens.too_long")


def _checked(user, places, present=()):
    """The places as they are stored. One that the person cannot find in their own tree does not exist for them, but
    one that the token has already may stay."""
    if places is None:
        return None
    if not places:
        # Nothing chosen is never everything.
        raise Invalid("token_without_places", message_key="tokens.without_places")
    found, answer = [], None
    for place in places:
        [(kind, id)] = place.items()
        stored = _stored(place)
        if stored in found:
            continue
        if stored not in (present or ()):
            answer = answer or tree.of(user.id)
            if kind == DEPARTMENT:
                tree.find_department(answer, id)
            else:
                _find_project(answer, id)
        found.append(stored)
    return found


def _stored(place):
    return {kind: str(id) for kind, id in place.items()}


def _find_project(answer, id):
    try:
        return tree.find(answer, PROJECT, id)
    except NotFound:
        return tree.find(answer, "list", id)


def _own(user, token_id):
    token = Token.objects.select_for_update().filter(id=token_id, account=user, revoked_at=None).first()
    if token is None:
        raise NotFound()
    return token


def new_secret(token, **values):
    """`ends_at`, and `renews` for one that opens nothing but gets the next two."""
    text = secret.new()
    TokenSecret.objects.create(token=token, digest=secret.digest(text), last_four=text[-4:], **values)
    return text


def _revoke(token, actor, because=None):
    token.revoked_at, token.revoked_by = timezone.now(), actor
    token.save(update_fields=["revoked_at", "revoked_by", "updated_at"])
    _log("revoked", actor, token, before=_named(token), after=because and {"because": because})


def _shortened(tokens, days):
    found = []
    for token in tokens.annotate(secret_made_at=Max("secrets__created_at")).order_by("id"):
        # That of a connection changes every hour. What the person allowed is as old as the connection.
        latest = (token.created_at if token.program else token.secret_made_at) + timedelta(days=days)
        if token.expires_at is None or token.expires_at > latest + timedelta(hours=1):
            token.expires_at = latest
            found.append(token)
    return found


def _tell(what, token, by, why=""):
    """Somebody else may be behind what adds to the rights of an account, so its person hears of it each time."""
    if token.account.is_bot:
        return _tell_of_bot(what, token, by or token.account, why)
    notify.send(
        MADE,
        [token.account_id],
        place={"token": token.id},
        title_key=f"tokens.{what}_title",
        text_key=f"tokens.{what}_text",
        params={"name": token.name, "host": (token.program or {}).get("host")},
        open={"type": "settings", "page": "api-tokens"},
    )


def _goes_on(token):
    entries = defaultdict(list)
    for entry in AuditEntry.objects.filter(via__id=str(token.id), target_type__in=_lasting):
        entries[entry.target_type].append(entry)
    return [
        {"kind": kind, "id": id, "name": name}
        for kind, some in entries.items()
        for id, name in _lasting[kind](token.account_id, some)
    ]


def _named(token):
    named = {"name": token.name, "person": str(token.account_id)}
    return named | {"program": token.program["host"]} if token.program else named


def _about(token):
    return _named(token) | {
        "areas": token_areas.logged(token.areas),
        "places": token.places,
        "expires_at": token.expires_at,
    }


def _log(what, actor, token, **values):
    audit.record(f"token.{what}", actor=actor, target_id=token.id, **values)
