# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Ways into other services: who may use them, what they hold, and calling with them.

One of a person is for that person alone. One of a department or of the organization is for those who may manage
automations there. A secret can be written and used, never read. It stays with its servers: whoever changes those has
to give it again."""

import base64
import re
from typing import NamedTuple

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from projectzero.auto import kinds as places
from projectzero.auto import rules
from projectzero.auto.flow import oauth, outside, scope, steps, texts
from projectzero.auto.flow.steps import Failed
from projectzero.auto.flow_models import Connection
from projectzero.auto.models import Rule
from projectzero.auto.registry import Bad
from projectzero.core import audit, i18n
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT_AUTOMATION_MANAGE
from projectzero.org.models import Department
from plane.db.models import User
from plane.license.utils.encryption import decrypt_data, encrypt_data

LIMIT = 50
PERSON = "person"
State = Connection.State
SLACK_HOST = "hooks.slack.com"
TEAMS_HOSTS = (".webhook.office.com", ".logic.azure.com", ".powerplatform.com")
# What the call itself decides, or what tells a server who is asking.
NOT_BY_HAND = (
    "host",
    "connection",
    "content-length",
    "transfer-encoding",
    "upgrade",
    "te",
    "trailer",
    "expect",
    "forwarded",
    "x-real-ip",
)
HEADER = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`|~-]{1,100}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

for _event in ("created", "changed", "deleted", "signed_in"):
    audit.register_action(f"connection.{_event}", "connection", keys=("name", "kind", "hosts", "keys"))


class Kind(NamedTuple):
    # Which steps take it: the `source` of their field.
    source: str
    # What a person fills in. Google and Microsoft have nothing: one signs in there.
    needs: tuple


KINDS = {
    "bearer": Kind("http", ("hosts", "secret")),
    "basic": Kind("http", ("hosts", "account", "secret")),
    "header": Kind("http", ("hosts", "account", "secret")),
    "slack": Kind("slack", ("secret",)),
    "teams": Kind("teams", ("secret",)),
    oauth.GOOGLE: Kind(oauth.GOOGLE, ()),
    oauth.MICROSOFT: Kind(oauth.MICROSOFT, ()),
}


# Who may use which.


def of(user_id):
    """Those that this person may use in automations and change."""
    found = Q(owner=user_id) | Q(department__in=rules.departments(user_id))
    if rules.manages_all(user_id):
        found |= Q(owner=None, department=None)
    return Connection.objects.filter(found, kind__in=KINDS)


def one(user_id, id, *, lock=False):
    rows = of(user_id)
    row = (rows.select_for_update(of=("self",)) if lock else rows).filter(id=id).first()
    if not row:
        raise NotFound()
    return row


def ready(user_id, id, source):
    """The connection for a step, or `Bad`. One of somebody else looks like one that is not there."""
    row = of(user_id).filter(id=scope.uuid_of(id)).first() if scope.uuid_of(id) else None
    if not row or KINDS[row.kind].source != source:
        raise Bad("no_connection")
    if row.state in (State.NEEDS_SECRET, State.NEEDS_SIGN_IN):
        raise Bad(f"connection_{row.state}")
    return row


# Showing and changing them.


def spots(user_id, locale):
    """Where this person may keep one."""
    departments = Department.objects.filter(id__in=rules.departments(user_id)).order_by("name_en", "id")
    every = rules.manages_all(user_id)
    if not every and not departments and not places.projects(user_id, PROJECT_AUTOMATION_MANAGE).exists():
        return []
    found = [{"place": {PERSON: True}, "label": steps.text("connection.person", locale)}]
    found += [
        {"place": {DEPARTMENT: str(row.id)}, "label": i18n.label(row.name_en, row.name_ar, locale)}
        for row in departments
    ]
    label = steps.text("connection.organization", locale)
    return [*found, {"place": {ORGANIZATION: True}, "label": label}] if every else found


def kinds(locale):
    found = []
    for key, kind in KINDS.items():
        why = outside.not_allowed() or (oauth.missing(key) if key in oauth.PROVIDERS else None)
        found.append(
            {
                "kind": key,
                "source": kind.source,
                "label": steps.text(f"connection.{key}", locale),
                "text": steps.text(f"connection.{key}_text", locale),
                "needs": list(kind.needs),
                "sign_in": key in oauth.PROVIDERS,
                "available": why is None,
                "why": why and {"code": why, "message": texts.problem(why, locale)},
            }
        )
    return found


def show(row, locale):
    if row.owner_id:
        place = {PERSON: True}
    else:
        place = {DEPARTMENT: row.department_id} if row.department_id else {ORGANIZATION: True}
    return {
        "id": row.id,
        "kind": row.kind,
        "source": KINDS[row.kind].source,
        "name": row.name,
        "place": place,
        "hosts": row.hosts,
        "account": row.account,
        "secret_set": bool(row.secret),
        "state": row.state,
        "problem": row.problem and {"code": row.problem, "message": texts.problem(row.problem, locale)},
        "checked_at": row.checked_at,
        "updated_at": row.updated_at,
    }


def _log(user, row, event, before=None, keys=()):
    audit.record(
        f"connection.{event}",
        actor=user,
        target_id=row.id,
        department_id=row.department_id,
        private=True,
        before=before,
        after=None if event == "deleted" else _logged(row) | ({"keys": sorted(keys)} if keys else {}),
    )


def _logged(row):
    return {"name": row.name, "kind": row.kind, "hosts": row.hosts}


@transaction.atomic
def create(user, given):
    where = given.get("place", {PERSON: True})
    row = Connection()
    if where == {PERSON: True}:
        if not spots(user.id, "en"):
            raise Refused()
        # Two at once must not both find room for the last one.
        User.objects.select_for_update(no_key=True).get(id=user.id)
        row.owner = user
    elif where == {ORGANIZATION: True}:
        rules.guard(user.id, where, lock=True)
    else:
        place = rules.place_of(where)
        if DEPARTMENT not in place:
            raise Bad("invalid_place", "place")
        rules.guard(user.id, place, lock=True)
        row.department_id = place[DEPARTMENT]
    if Connection.objects.filter(owner=row.owner_id, department=row.department_id).count() >= LIMIT:
        raise Conflict("too_many_connections", message_key="flows.too_many_connections")
    keys = _fill(row, {"name": None, "kind": None, **given})
    row.save()
    _log(user, row, "created", keys=keys)
    return row


@transaction.atomic
def change(user, id, given):
    """What is left out stays. Other servers or another kind delete the secret, unless a new one comes along."""
    row = one(user.id, id, lock=True)
    # Whoever gives a secret must have seen which servers get it.
    rules.check_seen(given, row.updated_at, "flows.connection_changed")
    if "place" in given:
        raise Bad("unexpected_parameter", "place")
    before = _logged(row)
    keys = _fill(row, given)
    row.save()
    _log(user, row, "changed", before, keys)
    return row


def _fill(row, given):
    """Put what a person gave into the row. Returns the names of the secrets that changed."""
    was = _way_in(row)
    if "kind" in given and given["kind"] != row.kind:
        if not isinstance(given["kind"], str) or given["kind"] not in KINDS:
            raise Bad("bad_value", "kind")
        row.kind, row.account = given["kind"], ""
        row.hosts = list(oauth.PROVIDERS[row.kind].hosts) if row.kind in oauth.PROVIDERS else []
    needs = KINDS[row.kind].needs
    if extra := {"hosts", "account", "secret"} & given.keys() - set(needs):
        raise Bad("unexpected_parameter", min(extra))
    if "name" in given:
        row.name = _text(given["name"], "name", 100)
    if "account" in given:
        row.account = _text(given["account"], "account", 255)
    if "hosts" in given:
        row.hosts = _hosts(given["hosts"])
    secret = _text(given["secret"], "secret", 4000) if given.get("secret") else ""
    if secret and "hosts" not in needs:
        # For Slack and Teams the address is the secret.
        row.hosts = [_host_of(row.kind, secret)]
    for key in set(needs) - {"secret"}:
        if not getattr(row, key):
            raise Bad("required", key)
    if row.kind == "header" and not is_free(row.account):
        raise Bad("bad_header", "account")
    if row.kind == "basic" and ":" in row.account:
        raise Bad("bad_text", "account")
    if secret:
        row.secret = encrypt_data(secret)
    elif was[:2] != _way_in(row)[:2]:
        row.secret = ""
    if was != _way_in(row) or not row.state:
        without = State.NEEDS_SECRET if needs else State.NEEDS_SIGN_IN
        row.state, row.problem, row.checked_at = State.OK if row.secret else without, None, None
    return ["secret"] if row.secret != was[-1] else []


def is_free(name):
    """Whether a person may choose this name for a header. Many servers read `_` as `-`."""
    plain = name.lower().replace("_", "-")
    return bool(HEADER.fullmatch(name)) and plain not in NOT_BY_HAND and not plain.startswith("x-forwarded-")


def _way_in(row):
    return row.kind, sorted(row.hosts), row.account, row.secret


def _text(value, path, most):
    value = value.strip() if isinstance(value, str) else value
    if value in (None, ""):
        raise Bad("required", path)
    if not isinstance(value, str) or len(value) > most or _CONTROL.search(value):
        raise Bad("bad_text", path)
    return value


def _hosts(value):
    if not isinstance(value, list) or not all(isinstance(each, str) for each in value):
        raise Bad("bad_value", "hosts")
    if len(value) > 10:
        raise Bad("too_many", "hosts")
    try:
        found = [outside.address_of(each if "://" in each else f"https://{each}")[1] for each in value if each.strip()]
    except Bad:
        raise Bad("bad_host", "hosts") from None
    return list(dict.fromkeys(found))


def _host_of(kind, address):
    try:
        address, host = outside.address_of(address)
    except Bad:
        address, host = "", ""
    known = host == SLACK_HOST if kind == "slack" else host.endswith(TEAMS_HOSTS)
    if not known or not address.startswith("https://"):
        raise Bad(f"bad_{kind}_address", "secret")
    return host


@transaction.atomic
def delete(user, id, *, force=False):
    row = one(user.id, id, lock=True)
    if not force and (used := _used_in(user.id, row)):
        raise Conflict("connection_in_use", {"flows": used}, message_key="flows.connection_in_use")
    _log(user, row, "deleted", _logged(row))
    row.delete()


def _used_in(user_id, row):
    """The flows with it that this person may see. That there are others stays unsaid."""
    names = [{"params": {"connection": str(row.id)}}]
    rows = Rule.objects.filter(Q(graph__nodes__contains=names) | Q(live__graph__nodes__contains=names))
    cache, found = {}, []
    for rule in rows.select_related("live").order_by("name", "id"):
        try:
            rules.guard(user_id, rule.place)
        except (NotFound, Refused):
            continue
        if rules.visible(user_id, rule, cache):
            found.append({"id": str(rule.id), "name": rule.name})
    return found


# Calling with them.


def secret_of(row):
    if row.kind in oauth.PROVIDERS:
        token = oauth.token(row)
        return outside.secret_of(row.hosts, {"authorization": f"Bearer {token}"}, token)
    if not (secret := decrypt_data(row.secret) if row.secret else ""):
        raise Failed("connection_needs_secret")
    if row.kind == "bearer":
        return outside.secret_of(row.hosts, {"authorization": f"Bearer {secret}"}, secret)
    if row.kind == "basic":
        pair = base64.b64encode(f"{row.account}:{secret}".encode()).decode()
        return outside.secret_of(row.hosts, {"authorization": f"Basic {pair}"}, secret, pair)
    if row.kind == "header":
        return outside.secret_of(row.hosts, {row.account.lower(): secret}, secret)
    return outside.secret_of(row.hosts, {}, secret)


def ask(row, method, address, json=None):
    """What a service answers, as data. `Failed` when it refuses."""
    secret = secret_of(row)
    headers, data = outside.as_json(json) if json is not None else ({}, None)
    answer = outside.call(method, address, headers={"accept": "application/json", **headers}, data=data, secret=secret)
    return outside.check(answer, secret).data or {}


def post(row, json):
    """For Slack and Teams, whose address is the secret."""
    secret, address = secret_of(row), decrypt_data(row.secret)
    headers, data = outside.as_json(json)
    return outside.call("POST", address, headers=headers, data=data, secret=secret), secret


def test(user, id):
    """Try it out, without leaving anything there, and keep how it went."""
    row = one(user.id, id)
    if why := outside.not_allowed():
        raise Bad(why)
    row = ready(user.id, id, KINDS[row.kind].source)
    try:
        _try(row)
        state, problem = State.OK, None
    except Failed as failed:
        problem = failed.code
        state = State.NEEDS_SIGN_IN if problem == "connection_needs_sign_in" else State.FAILED
    same = Connection.objects.filter(id=row.id, hosts=row.hosts, kind=row.kind, updated_at=row.updated_at)
    same.update(state=state, problem=problem, checked_at=timezone.now())
    return one(user.id, id)


def _try(row):
    if row.kind in oauth.PROVIDERS:
        ask(row, "GET", oauth.PROVIDERS[row.kind].who)
    elif row.kind == "slack":
        # It answers 400 to a message without a text, and something else to an address that no longer works.
        answer, secret = post(row, {})
        if answer.status != 400:
            outside.check(answer, secret)
    elif row.kind == "teams":
        # Any message would arrive in the channel, so this only shows that somebody answers.
        outside.call("GET", decrypt_data(row.secret), secret=secret_of(row))
    else:
        secret = secret_of(row)
        answer = outside.call("GET", f"https://{row.hosts[0]}/", secret=secret, stay=False)
        # What a server says about its first page is of no interest, except that it does not know who calls.
        if answer.status == 401:
            outside.check(answer, secret)


def sign_in(user, id):
    """The address where the person signs in for a connection of Google or Microsoft."""
    row = one(user.id, id)
    if why := outside.not_allowed():
        raise Bad(why)
    if row.kind not in oauth.PROVIDERS:
        raise Bad("bad_value", "kind")
    return oauth.start(user, row)


# Accounts outside of automations. Everybody may have one of each such kind, for what they do themselves.


def own(user, kind):
    """The person's account, or `Bad` when they still have to sign in."""
    row = Connection.objects.filter(owner=user, kind=kind).first()
    if not row or row.state == State.NEEDS_SIGN_IN:
        raise Bad("connection_needs_sign_in")
    return row


@transaction.atomic
def sign_in_own(user, kind):
    """The address where the person signs in."""
    if why := outside.not_allowed():
        raise Bad(why)
    User.objects.select_for_update(no_key=True).get(id=user.id)
    row = Connection.objects.filter(owner=user, kind=kind).first()
    if row is None:
        name = steps.text(f"connection.{kind}", i18n.locale_of(user))
        hosts = list(oauth.PROVIDERS[kind].hosts)
        row = Connection.objects.create(owner=user, kind=kind, name=name, hosts=hosts, state=State.NEEDS_SIGN_IN)
        _log(user, row, "created")
    return oauth.start(user, row)


@transaction.atomic
def forget_own(user, kind):
    for row in Connection.objects.select_for_update().filter(owner=user, kind=kind):
        _log(user, row, "deleted", _logged(row))
        row.delete()


def signed_in(user, came_to, state, code):
    """The person came back. Returns what went wrong, or None."""
    begun = oauth.begun_by(user, came_to, state)
    if not begun:
        return oauth.OVER
    kind = begun["kind"]
    rows = of(user.id) if kind in KINDS else Connection.objects.filter(owner=user)
    rows = rows.filter(id=begun["connection"], kind=kind)
    if not rows.exists():
        return oauth.OVER
    if why := outside.not_allowed():
        return why
    try:
        secret, account = oauth.trade(kind, code, begun["proof"])
    except Failed as failed:
        return failed.code
    with transaction.atomic():
        if not (row := rows.select_for_update(of=("self",)).first()):
            return oauth.OVER
        row.secret, row.account, row.state, row.problem = encrypt_data(secret), account[:255], State.OK, None
        row.checked_at = timezone.now()
        row.save()
        _log(user, row, "signed_in", keys=["secret"])
    return None
