# SPDX-License-Identifier: AGPL-3.0-only

"""No service account has more than whoever gave it.

A service account works for whoever has its token, so everybody who gives it a role or a token holds all of that
themselves, in the same place. `org.access.manage` lifts this for people and not here: an org admin would otherwise
read through an account what is closed to them. It is asked when a role is given, and once more at the end of every
change, because an account also gains when its role is changed or when a place moves under another one.

Paused accounts count too. So nothing has to be asked when one goes on.
"""

from collections import defaultdict

from projectzero.core import by_token
from projectzero.core.errors import Invalid, Refused
from projectzero.core.permissions import CATALOGUE, ORG_SERVICE_ACCOUNTS_MANAGE, ORGANIZATION, OWNER, TYPE
from projectzero.org.access import limits, places, read
from projectzero.org.models import AudienceEntry
from plane.db.models import User

_role_limits = []


def register_role_limits(fn):
    """`fn()` gives (place, IDs of roles) for each thing in a place that is open only to those roles, such as a field.
    A permission does not tell of these."""
    _role_limits.append(fn)
    return fn


def manages(user_id):
    return read.can(user_id, ORG_SERVICE_ACCOUNTS_MANAGE, {ORGANIZATION: True})


def may_give(user_id, role, place):
    """Whether `check_grant` would let this person give a service account the role in the place."""
    keys = limits.keys_of(role)
    return manages(user_id) and not keys & OWNER and not _missing(user_id, keys, places.key(place))


def check_grant(actor, role, audience, place):
    """For a role that is given to a service account by name. Also when the account has it already."""
    named = audience.entries.filter(user__pz_service_account__isnull=False).select_related("user").first()
    if named is None:
        return
    account = named.user
    if by_token.current() or not manages(actor.id):
        raise Refused()
    if audience.entries.count() > 1:
        # Whoever ends the access of the account would take the role from the others too.
        raise Invalid("service_account_alone", message_key="service_accounts.alone")
    keys = limits.keys_of(role)
    if keys & OWNER:
        raise _no_admin(account)
    if missing := _missing(actor.id, keys, places.key(places.given(place))):
        raise _too_much(account, missing)


def check_token(actor, account, token_places):
    """Whoever gets a secret of the account can do with it what the account can do in the places of the token."""
    now = held([account.id]).get(account.id, {})
    if token_places is not None:
        tree = places.tree()
        inside = {spot for place in token_places for spot in tree.under(places.key(places.given(place)))}
        now = {place: there for place, there in now.items() if place in inside}
    keys, more = _lacks(actor.id, now, {})
    if keys or more:
        raise Refused(
            "service_account_has_more",
            {"account": str(account.id), "name": account.display_name, "permissions": sorted(keys)},
            message_key="service_accounts.has_more",
        )


def check_limits(actor, place, before, now):
    """For a thing that is open to other roles than before, one set of IDs for each of its limits and None for
    everybody. Such a change is none of `changes`, so `compare` does not see it."""
    tree, spot = places.tree(), places.key(place)
    mine = _roles(read.whole(actor.id), spot, tree)
    # What is open to everybody was so for the account too, or is now for the actor as well.
    limits_now = [pair for pair in zip(before, now, strict=True) if None not in pair and not mine & pair[1]]
    for user_id, there in held().items() if limits_now else ():
        theirs = _roles(there, spot, tree)
        if any(theirs & new and not theirs & old for old, new in limits_now):
            raise _too_much(User.objects.get(id=user_id), ())


def held(account_ids=None):
    """{account ID: what `read.whole` gives for a person}, for these accounts or for every one with a role."""
    named = AudienceEntry.objects.filter(user__pz_service_account__deleted_at=None, audience__grants__revoked_at=None)
    named = named.filter(user__pz_service_account__isnull=False)
    if account_ids is not None:
        named = named.filter(user__in=account_ids)
    of_audience = defaultdict(set)
    for user_id, audience_id in named.values_list("user_id", "audience_id"):
        of_audience[audience_id].add(user_id)
    if not of_audience:
        return {}
    grants = defaultdict(list)
    for grant in read.live_grants().filter(audience__in=of_audience).select_related("role"):
        for user_id in of_audience[grant.audience_id]:
            grants[user_id].append(grant)
    tree = places.tree()
    return {user_id: read.from_grants(theirs, tree) for user_id, theirs in grants.items()}


def remember(ch):
    ch.before["service_accounts"] = held()


def compare(ch):
    """Whoever creates a place gave what reaches it, and nothing in it was closed to them. So a new place is no gain."""
    new = None
    for user_id, now in held().items():
        before = ch.before["service_accounts"].get(user_id, {})
        if now == before:
            continue
        if any(there.flowing & OWNER for there in now.values()):
            raise _no_admin(User.objects.get(id=user_id))
        if new is None:
            new = set(places.tree().parent) - ch.before["places"]
        keys, more = _lacks(ch.actor and ch.actor.id, now, before, new)
        if keys or more:
            raise _too_much(User.objects.get(id=user_id), keys)


def _lacks(user_id, now, before, new=()):
    """The keys that `now` has more than `before` and the person does not hold, and whether there is a thing that only
    some roles open, open in `now` and neither in `before` nor to the person."""
    gained = {
        place: {key for key in there.flowing - before.get(place, read.Held()).flowing if _acts(key, place)}
        for place, there in now.items()
        if place not in new
    }
    mine = read.whole(user_id) if user_id else {}
    keys = set().union(*(keys - limits.may_pass_on(mine, place) for place, keys in gained.items() if keys))
    tree = places.tree()
    more = any(
        _roles(now, place, tree) & roles and not (_roles(before, place, tree) | _roles(mine, place, tree)) & roles
        for limits_of in _role_limits
        for place, roles in limits_of()
        if place not in new
    )
    return keys, more


def _missing(user_id, keys, place):
    return {key for key in keys if _acts(key, place)} - limits.may_pass_on(read.held(user_id), place)


def _roles(held, place, tree):
    """As `items.field_access` counts them: those in the place, and those on the request types in it."""
    return {
        role
        for spot, there in held.items()
        if spot == place or spot[0] == TYPE and place in tree.chain(spot)
        for role in there.roles
    }


def _acts(key, place):
    """Whether the key does something there or further down. A role may hold others, which give nothing."""
    kinds = CATALOGUE[key].acts_on
    return place[0] in kinds if CATALOGUE[key].direct else bool(kinds & limits.UNDER[place[0]])


def _no_admin(account):
    return Refused("service_account_no_admin", _named(account), message_key="service_accounts.no_admin")


def _too_much(account, keys):
    details = _named(account) | {"permissions": sorted(keys)}
    return Refused("service_account_gains_too_much", details, message_key="service_accounts.gains_too_much")


def _named(account):
    return {"account": str(account.id), "name": account.display_name}
