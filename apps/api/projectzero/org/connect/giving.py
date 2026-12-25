# SPDX-License-Identifier: AGPL-3.0-only

"""Codes, and the secrets that a program gets for one.

A code works once and for a minute. The secret for calls works for an hour, and the one for renewing changes at each
use. Whatever is used a second time was copied by somebody, so everything given for it ends: nobody can say which of
the two is the thief. One repeat is honest: that of a renewal whose answer never arrived, so that nobody used it.
"""

import re
from base64 import urlsafe_b64encode
from datetime import timedelta
from hashlib import sha256

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from projectzero.core.errors import PzError, Refused
from projectzero.core.models import OrgSettings
from projectzero.org.connect import Wrong, finding, programs
from projectzero.org.models import ConnectCode, TokenSecret
from projectzero.org.tokens import secret, service
from projectzero.org.tokens.areas import logged

CODE_WORKS = timedelta(minutes=1)
CALLS_WORK = timedelta(hours=1)
# How long the used ones are known, to notice when somebody tries one again.
CODES_KEPT, SECRETS_KEPT = timedelta(days=1), timedelta(days=30)
# How long a renewal may be repeated.
REPEATS = timedelta(seconds=30)
_VERIFIER = re.compile(r"[A-Za-z0-9._~-]{43,128}")


def allow(user, question, *, areas, places, expires_at):
    """The person said yes. Gives the address that takes the code to the program."""
    if user.is_bot:
        raise Refused()
    now, text = timezone.now(), secret.new()
    with transaction.atomic():
        ConnectCode.objects.filter(created_at__lt=now - CODES_KEPT).delete()
        code = ConnectCode.objects.create(
            digest=secret.digest(text),
            account=user,
            program={"id": question.program.id, "name": question.program.name, "host": question.host},
            address=question.address,
            challenge=question.challenge,
            areas=areas,
            places=service.places_for_program(user, places, expires_at),
            expires_at=expires_at,
            ends_at=now + CODE_WORKS,
        )
        service.log_consent(code)
    return question.answer(code=text)


def exchange(form):
    """The first secrets of a connection, for a code."""
    with transaction.atomic():
        text = form.get("code", "")
        known = ConnectCode.objects.select_for_update().filter(digest=secret.digest(text)).first()
        if known is None:
            raise Wrong("invalid_grant", "This code is not known.")
        # First, so that nobody ends a connection with a code that they only saw go by.
        _check_proof(known, form)
        if known.used_at is None:
            if known.ends_at <= timezone.now():
                raise Wrong("invalid_grant", "This code is over. It works for a minute.")
            _check_resource(form)
            return _begin(known)
        service.end_misused(known.token_id)
    raise Wrong("invalid_grant", "This code was used before. What was given for it has ended.")


def renew(form):
    """New secrets for the one that renews. It stops at once."""
    with transaction.atomic():
        known = _known(form.get("refresh_token", ""))
        if known is None or not known.renews or known.token.program["id"] != form.get("client_id"):
            raise Wrong("invalid_grant", "This refresh token is not known, or belongs to another client.")
        if known.ends_at is None or _is_repeat(known):
            _check_live(known.token)
            _check_resource(form)
            known.heirs.all().delete()
            if known.ends_at is None:
                _use_up(known)
            return _secrets(known.token, after=known)
        service.end_misused(known.token_id)
    raise Wrong("invalid_grant", "This refresh token was used before. The connection has ended.")


def end(form):
    """The program is done with a secret (RFC 7009). One that is not known, or of another program, is no error, because
    there is nothing left to do about it. Without the one that renews, the connection is over."""
    with transaction.atomic():
        known = _known(form.get("token", ""))
        if known is None or known.token.program["id"] != form.get("client_id"):
            return
        if not known.renews:
            known.ends_at = min(known.ends_at, timezone.now())
            known.save(update_fields=["ends_at", "updated_at"])
        elif known.ends_at is None:
            service.end_by_program(known.token_id)


def _known(text):
    """A secret of a connection. Its token is locked first, and everything here that changes the secrets of one does
    that. So of two calls that come together, the second one sees what the first one did."""
    rows = TokenSecret.objects.filter(digest=secret.digest(text), token__program__isnull=False)
    token_id = rows.values_list("token_id", flat=True).first()
    token = token_id and service.locked(token_id)
    known = token and rows.first()
    if known:
        known.token = token
    return known


def _is_repeat(known):
    """Whether this renewal is asked for again because its answer was lost, or because two processes of a program share
    what they store. A thief is the other case in which it comes twice, but then one of the two uses what they got. The
    call that uses it first waits for this lock, or this one for that call."""
    return known.ends_at > timezone.now() - REPEATS and not any(
        heir.used_at for heir in known.heirs.select_for_update()
    )


def _use_up(known):
    now = timezone.now()
    known.used_at = known.ends_at = now
    known.save(update_fields=["used_at", "ends_at", "updated_at"])
    known.token.secrets.filter(renews=False, ends_at__lt=now).delete()
    known.token.secrets.filter(ends_at__lt=now - SECRETS_KEPT).delete()


def _check_live(token):
    state = service.state_of(token, OrgSettings.get())
    if token.account.is_active and state == service.PAUSED:
        # Not "invalid_grant", for which a program throws away what works again once this is switched on.
        raise Wrong("temporarily_unavailable", "The organization has switched this off for now.", status=503)
    if not token.account.is_active or state != service.LIVE:
        raise Wrong("invalid_grant", "This connection has ended.")


def _check_proof(code, form):
    if form.get("client_id") != code.program["id"]:
        raise Wrong("invalid_grant", "This code belongs to another client.")
    # OAuth 2.1 no longer sends it here, and the versions before do.
    if form.get("redirect_uri", code.address) != code.address:
        raise Wrong("invalid_grant", "redirect_uri is not the one that the code was sent to.")
    verifier = form.get("code_verifier", "")
    proof = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=")
    if not _VERIFIER.fullmatch(verifier) or not constant_time_compare(proof, code.challenge):
        raise Wrong("invalid_grant", "code_verifier does not fit the code_challenge.")


def _check_resource(form):
    if not all(finding.is_ours(each) for each in form.getlist("resource")):
        raise Wrong("invalid_target", f"Access is given for {finding.resource()['resource']} only.")


def _begin(code):
    try:
        token = service.connect(code)
    except PzError:
        # Within this minute the person was deactivated, lost a place, or the organization changed its rules.
        raise Wrong("invalid_grant", "The person cannot give this access any more.") from None
    code.used_at, code.token = timezone.now(), token
    code.save()
    programs.remember_use(code.program["id"])
    return _secrets(token)


def _secrets(token, after=None):
    now = timezone.now()
    until = min(now + CALLS_WORK, token.expires_at or now + CALLS_WORK)
    return {
        "access_token": service.new_secret(token, after=after, ends_at=until),
        "token_type": "Bearer",
        "expires_in": int((until - now).total_seconds()),
        "refresh_token": service.new_secret(token, after=after, renews=True),
        # What the person chose, whatever the program asked for.
        "scope": " ".join(logged(token.areas)),
    }
