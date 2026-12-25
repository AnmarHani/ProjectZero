# SPDX-License-Identifier: AGPL-3.0-only

"""Service accounts: accounts of programs, which have a name, a picture and access of their own.

Such an account is in Plane a user that is a bot. It has no password and no address that an email could reach, and
Plane refuses every sign-in of a bot, so a token is the only way in. It is in no team, no department and not in
"everyone": it has the roles that name it, see `access.machines`. Deleting one ends its roles and its tokens for good.
Its row stays, so what it made still says who made it.

What it has sent and what it owns is open to it without a role, so no comparison of roles finds it. The responsible
person looks after what it has sent. Whoever else gets there, by a token or by naming somebody, says why.
"""

import uuid
from collections import defaultdict
from contextlib import contextmanager

from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Exists, OuterRef, Q

from projectzero.core import audit, branding, by_token, hooks, notify
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_SERVICE_ACCOUNTS_MANAGE, ORGANIZATION, PROJECT, PROJECT_READ
from projectzero.org import access, changes, deactivation, grants, people
from projectzero.org.access import machines, reach
from projectzero.org.models import ServiceAccount, Token
from projectzero.org.tokens import service as tokens
from plane.db.models import FileAsset, Profile, ProjectMember, User

ALONE = "service_account.without_responsible"
TOKEN_MADE = "service_account.token_made"
HANDED_OVER = "service_account.handed_over"
# Why something that an account set up does not run. It goes on with the account.
PAUSED = "account_paused"

# `opened`: those who manage service accounts can read what it has sent, because nobody else looks after it.
for _action in ("made", "changed", "paused", "resumed", "deleted", "opened"):
    audit.register_action(f"service_account.{_action}", "service_account", keys=("name", "responsible_id", "parts"))
notify.register_kind(ALONE, about_item=False, needs_action=True)
notify.register_kind(TOKEN_MADE, about_item=False)
notify.register_kind(HANDED_OVER, about_item=False)

_seen, _resumed, _owned = [], [], defaultdict(list)


def register_seen(fn):
    """`fn(user_id)` gives the IDs of the service accounts whose work this person sees in some other place than a
    project, so that their names are known there."""
    _seen.append(fn)
    return fn


def register_owned(area):
    """`fn(account_id)` says whether the account sent, wrote or owns something of this area that no role opens. Every
    new thing that has an owner needs one, if an address for tokens shows it."""

    def keep(fn):
        _owned[area].append(fn)
        return fn

    return keep


def on_resume(fn):
    """`fn(account, viewer)` starts again what stopped only because the account was paused. It gives a row for each
    thing that could not start, `{"kind", "id", "name"}`, with None for what the viewer may not know."""
    _resumed.append(fn)
    return fn


def owns(account_id, areas):
    return any(fn(account_id) for area in areas for fn in _owned[area])


def has_sent(account_id):
    """Whether there is something that opens to whoever looks after the account."""
    return hooks.call("account_has_sent", account_id, default=False)


def known():
    return ServiceAccount.objects.filter(deleted_at=None).select_related("user__avatar_asset", "responsible", "made_by")


def find(account_id):
    account = known().filter(user=account_id).first()
    if account is None:
        raise NotFound()
    return account


def make(ch, *, name, purpose, responsible):
    key = uuid.uuid4().hex
    user = User.objects.create(
        username=key,
        email=f"service-{key}@projectzero.invalid",
        password=make_password(None),
        is_password_autoset=True,
        first_name=name,
        display_name=name,
        is_bot=True,
    )
    Profile.objects.create(user=user, language=OrgSettings.get().default_locale, is_onboarded=True)
    account = ServiceAccount.objects.create(user=user, purpose=purpose, responsible=responsible, made_by=ch.actor)
    _log(ch, "made", account, after=_about(account))
    return account


def change(ch, account_id, values):
    """The name, the purpose and the responsible person. What is left out stays as it is."""
    account = find(account_id)
    old, new = account.responsible, values.get("responsible", account.responsible)
    sent = old != new and has_sent(account.user_id)
    if sent and not ch.reason:
        raise _why(account)
    before = {key: value for key, value in _about(account).items() if key.removesuffix("_id") in values}
    # What it is for is known to those who manage accounts. The log has other readers, and tells only that it changed.
    parts = {"parts": ["purpose"]} if values.get("purpose", account.purpose) != account.purpose else {}
    if "name" in values:
        account.user.first_name = account.user.display_name = values["name"]
        account.user.save(update_fields=["first_name", "display_name"])
    account.purpose = values.get("purpose", account.purpose)
    account.responsible = values.get("responsible", account.responsible)
    after = {key: value for key, value in _about(account).items() if key in before}
    if before != after or parts:
        account.save()
        _log(ch, "changed", account, before=before or None, after=_named(account) | after | parts)
    if old != new:
        _tell_of_responsible(ch, account, old, "sent" if sent else "")
    return account


def _tell_of_responsible(ch, account, old, sent):
    params = {"account": account.user.display_name, "name": account.responsible.display_name}
    params |= {"actor": ch.actor.display_name, "reason": ch.reason}
    for who, title in ((account.responsible, "yours"), (old, "not_yours")):
        _tell(
            HANDED_OVER,
            {who and who.id} - {None, ch.actor.id},
            account,
            title_key=f"service_accounts.{title}_title",
            text_key="service_accounts." + "_".join(filter(None, (title, sent, "text"))),
            params=params,
        )


def set_picture(ch, account_id, image):
    """An `Image` from `branding.read_upload`, or None to remove the picture. Everybody who sees a name sees it, at
    Plane's own address for pictures of people, so it is a photo or a drawing without anything that runs."""
    if image and image.type == branding.SVG:
        raise Invalid("picture_wrong_type", message_key="forms.picture_wrong_type")
    account = find(account_id)
    old = account.user.avatar_asset
    if image is None and old is None:
        return account
    account.user.avatar_asset = image and FileAsset.objects.create(
        asset=ContentFile(image.data, name=f"picture.{branding.EXTENSIONS[image.type]}"),
        attributes={"type": image.type},
        size=len(image.data),
        entity_type=FileAsset.EntityTypeContext.USER_AVATAR,
        user=account.user,
        is_uploaded=True,
    )
    account.user.save(update_fields=["avatar_asset"])
    if old:
        old.delete()
    _log(ch, "changed", account, after=_named(account) | {"parts": ["picture"]})
    return account


def pause(ch, account_id):
    """Its tokens stop at once and work again when it goes on. Its roles stay."""
    _set_active(ch, account_id, False, "paused")


def resume(ch, account_id):
    """`start_again` comes after the change."""
    _set_active(ch, account_id, True, "resumed")


def start_again(account_id, viewer):
    """What stopped because the account was paused, each on its own. Gives the rows of what could not start."""
    account = find(account_id).user
    return [row for fn in _resumed for row in fn(account, viewer)]


def is_paused(user_id):
    """Of a person, and of an account that was deleted, never."""
    return ServiceAccount.objects.filter(user=user_id, user__is_active=False, deleted_at=None).exists()


def _set_active(ch, account_id, active, action):
    account = find(account_id)
    if account.user.is_active == active:
        return
    account.user.is_active = active
    account.user.save(update_fields=["is_active"])
    ch.affected_users.add(account.user_id)
    _log(ch, action, account, after=_named(account))


def delete(ch, account_id):
    account = find(account_id)
    grants.forget(ch, account.user_id)
    tokens.revoke_all(account.user, ch.actor)
    account.user.is_active = False
    account.user.save(update_fields=["is_active"])
    account.deleted_at = ch.started_at
    account.save()
    ch.affected_users.add(account.user_id)
    _log(ch, "deleted", account, before=_about(account))


def make_token(actor, account_id, *, reason="", **values):
    with _checked(actor, account_id, values, reason=reason) as (account, why):
        if not account.user.is_active:
            raise Conflict("service_account_paused", message_key="service_accounts.paused")
        return tokens.make(account.user, by=actor, why=why, **values)


def _tell_of_token(what, token, actor, why):
    account = find(token.account_id)
    _tell(
        TOKEN_MADE,
        {account.responsible_id} - {None, actor.id},
        account,
        title_key=f"service_accounts.token_{what}_title",
        text_key="service_accounts.token_opens_text" if why else f"service_accounts.token_{what}_text",
        params={
            "name": token.name,
            "account": account.user.display_name,
            "actor": actor.display_name,
            "reason": why,
        },
    )


tokens.tell_of_bots_with(_tell_of_token)


def change_token(actor, account_id, token_id, values, reason=""):
    with _checked(actor, account_id, values, token_id, reason) as (account, why):
        return tokens.change(account.user, token_id, values, by=actor, why=why)


def rotate_token(actor, account_id, token_id, *, reason="", **values):
    with _checked(actor, account_id, None, token_id, reason) as (account, why):
        return tokens.rotate(account.user, token_id, by=actor, why=why, **values)


def revoke_token(actor, account_id, token_id):
    """Always possible, also for somebody who holds less than the account."""
    return tokens.revoke(find(account_id).user, token_id, by=actor)


@contextmanager
def _checked(actor, account_id, values, token_id=None, reason=""):
    """The account, for somebody who holds all that it can do in the places of the token, and why they get to what it
    has sent and owns, if they do. No role changes meanwhile. Without `values` the token gets a new secret."""
    with transaction.atomic():
        changes.wait_for_others()
        if not machines.manages(actor.id):
            raise Refused()
        account = find(account_id)
        areas, places = (values or {}).get("areas"), (values or {}).get("places")
        if "personal" in (areas or ()):
            raise Invalid("service_account_not_personal", message_key="service_accounts.not_personal")
        token = None
        if token_id is not None:
            token = Token.objects.filter(id=token_id, account=account.user, revoked_at=None).first()
            if token is None:
                raise NotFound()
            areas = areas or token.areas
            if not values or "places" not in values:
                places = token.places
        machines.check_token(actor, account.user, places)
        # A new name, or less than before, opens nothing.
        opens = token is None or values is None or tokens.has_more(token, **values)
        yield account, _opened(actor, account, areas, reason) if opens else ""


def _opened(actor, account, areas, reason):
    """The reason of somebody who does not look after the account and gets to something of its own."""
    if account.user_id in looked_after_by(actor.id) or not owns(account.user_id, areas):
        return ""
    if not reason.strip():
        raise _why(account)
    audit.record(
        reach.SELF_GRANTED,
        actor=actor,
        target_id=actor.id,
        reason=reason,
        after={"grows": [{"kind": "looks_after", "id": account.user_id}]},
    )
    return reason.strip()


def _why(account):
    """As `reach` asks for it."""
    grows = [{"kind": "looks_after", "id": account.user_id, "label": account.user.display_name}]
    return Invalid("reason_required", {"grows": grows}, message_key="service_accounts.reason_required")


@changes.once_per_request
def looked_after_by(user_id):
    """The IDs of the accounts, also of deleted ones, whose requests this person looks after."""
    theirs = Q(responsible=user_id)
    if machines.manages(user_id):
        theirs |= Q(responsible=None) | Q(responsible__is_active=False)
    return set(ServiceAccount.objects.filter(theirs).values_list("user_id", flat=True))


def responsible_for(account_id):
    """The responsible person if there is one who works here, or None."""
    return people.active().filter(id__in=ServiceAccount.objects.filter(user=account_id).values("responsible")).first()


def keepers(account_id):
    """The IDs of the people who look after what the account sends. Nobody for the ID of anybody else."""
    if not ServiceAccount.objects.filter(user=account_id).exists():
        return set()
    responsible = responsible_for(account_id)
    return {responsible.id} if responsible else managers()


def managers():
    return access.holders(ORG_SERVICE_ACCOUNTS_MANAGE, {ORGANIZATION: True})


def seen_by(user_id):
    """The accounts, also deleted ones, that this person may know by name and picture: those that are or were in a
    project they may read, and those whose work they see elsewhere."""
    accounts = ServiceAccount.objects.select_related("user__avatar_asset").order_by("user__display_name", "user")
    by_hand = by_token.current() is None
    if by_hand and machines.manages(user_id):
        return accounts
    projects = [place[PROJECT] for place in access.places_with(user_id, PROJECT_READ)]
    # With the rows that ended, because what the account made there still names it.
    there = ProjectMember.all_objects.filter(member=OuterRef("user"), project__in=projects)
    elsewhere = set().union(*(fn(user_id) for fn in _seen)) if by_hand else ()
    return accounts.filter(Exists(there) | Q(user__in=elsewhere))


@deactivation.register_follow_up
@transaction.atomic
def _without_responsible(user_id):
    """The accounts go on. Until somebody else is responsible, those who manage them look after their requests, also
    after those of deleted ones."""
    theirs = ServiceAccount.objects.filter(responsible=user_id, responsible__is_active=False)
    for account in theirs.select_related("user", "responsible"):
        sent = has_sent(account.user_id)
        if sent:
            about = _named(account) | {"responsible_id": account.responsible_id}
            audit.record("service_account.opened", actor=None, target_id=account.user_id, after=about)
        if account.deleted_at:
            continue
        _tell(
            ALONE,
            managers(),
            account,
            title_key="service_accounts.alone_title",
            text_key="service_accounts.alone_sent_text" if sent else "service_accounts.alone_text",
            params={"account": account.user.display_name, "name": account.responsible.display_name},
        )


def _tell(kind, people, account, **texts):
    """The notice opens the page of the account, except for those to whom that page is closed."""
    may, page = managers(), {"type": "settings", "page": f"api/{account.user_id}"}
    for some, open in ((people & may, page), (people - may, None)):
        if some:
            notify.send(kind, some, place={"service_account": account.user_id}, open=open, **texts)


def _about(account):
    return _named(account) | {"responsible_id": account.responsible_id}


def _named(account):
    return {"name": account.user.display_name}


def _log(ch, what, account, **values):
    ch.audit(f"service_account.{what}", target_id=account.user_id, **values)
