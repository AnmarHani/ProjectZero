# SPDX-License-Identifier: AGPL-3.0-only

"""Joining a team: by its invite link, or by asking from inside.

    with changes.change(request.user) as ch:
        link, url = team_joins.make_link(ch, team)

Nobody gets in before somebody who chooses the team's members approves: a lead, or while it has none the managers of
its department or the org admins, which is what `teams.CHOOSE_MEMBERS` says. A person who has no account
yet is known by the address and name that their sign-in provider gave, and gets an ordinary invitation with the team in
it once approved.

A link holds a secret of which only a hash is kept, as an invitation does. It works for seven days and only for
addresses of the organization's own domains, and nothing that answers before sign-in names the team.
"""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from projectzero.core import audit, notify
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_MEMBERS_MANAGE,
    ORG_GROUPS_MANAGE,
    ORG_PEOPLE_MANAGE,
    ORGANIZATION,
)
from projectzero.org import access, changes, identity, invitations, people, teams
from projectzero.org.models import Provider, Team, TeamJoin, TeamLink, TeamMember
from projectzero.org.workspace import the_workspace
from plane.db.models import User
from plane.utils.host import base_host

KIND = "team"
LINK_DAYS = 7
USES_PER_HOUR = 20
MAX_WAITING = 5
WAITING_FOR = timedelta(days=30)
SIGNIN_SECONDS = 10 * 60
# Where the token of a link waits between the page behind it and the end of a sign-in with a provider.
SESSION_KEY = "pz_team_link"

WAITING_NOTICE = "team.join_waiting"
INVITED_NOTICE = "team.join_invited"
DECLINED_NOTICE = "team.join_declined"


def _undecided(user_id, ids):
    """The teams where somebody still waits for this person to decide."""
    teams = Team.objects.filter(id__in=ids, joins__in=pending()).distinct()
    return {str(team.id) for team in teams if user_id in deciders(team)}


notify.register_kind(DECLINED_NOTICE, about_item=False)
notify.register_kind(
    WAITING_NOTICE, about_item=False, needs_action=True, label_key="teams.join_waiting_kind", waits=_undecided
)
notify.register_kind(INVITED_NOTICE, about_item=False)

audit.register_action("team.link_created", KIND, keys=("expires_at",))
audit.register_action("team.link_ended", KIND)
audit.register_action("team.join_asked", KIND, keys=("user_id", "email", "via"))
audit.register_action("team.join_approved", KIND, keys=("user_id", "email", "via"))
audit.register_action("team.join_declined", KIND, keys=("user_id", "email", "via"))


# The link


def make_link(ch, team):
    """A new link for the team. The one it had ends. Returns the row and the address, which is shown once."""
    end_link(ch, team)
    secret = secrets.token_urlsafe(32)
    link = TeamLink.objects.create(
        team=team,
        token_hash=_hash(secret),
        created_by=ch.actor,
        expires_at=timezone.now() + timedelta(days=LINK_DAYS),
    )
    ch.audit(
        "team.link_created", target_id=team.id, department_id=team.department_id, after={"expires_at": link.expires_at}
    )
    return link, f"{base_host(None, is_app=True)}/join/{secret}"


def end_link(ch, team):
    """Ends the team's link at once. Says whether it had one."""
    if ended := _end(ch, team):
        ch.audit("team.link_ended", target_id=team.id, department_id=team.department_id)
    return ended


def live_link(team):
    return (
        TeamLink.objects.select_related("created_by")
        .filter(team=team, revoked_at=None, expires_at__gt=timezone.now())
        .first()
    )


def link_of(secret):
    """The link that this secret opens, or None when it never existed, ended or was replaced."""
    if not secret:
        return None
    return _find(_hash(secret))


def _find(digest):
    return (
        TeamLink.objects.filter(token_hash=digest, revoked_at=None, expires_at__gt=timezone.now())
        .select_related("team")
        .first()
    )


def _use(link):
    """All callers hold the organization change lock. Count uses in the preceding hour across all workers."""
    if not link:
        return False
    key = f"pz:team-link:{link.id}"
    now = timezone.now().timestamp()
    recent = [at for at in cache.get(key, ()) if at > now - 3600]
    if len(recent) >= USES_PER_HOUR:
        return False
    cache.set(key, [*recent, now], timeout=3600)
    return True


def _end(ch, team):
    return TeamLink.objects.filter(team=team, revoked_at=None).update(revoked_at=timezone.now())


def org_domains():
    """The organization's own domains: those that any of its sign-in methods accepts."""
    return {
        domain.lower() for domains in Provider.objects.values_list("allowed_domains", flat=True) for domain in domains
    }


def is_ours(email):
    return identity.domain_of(email) in org_domains()


# Asking


def by_link(ch, secret, user):
    """A signed-in person used a link. Returns their request, which waits for a decision."""
    link = link_of(secret)
    if not _use(link):
        raise NotFound()
    if not is_ours(user.email):
        raise Refused("not_our_address", {"organization": the_workspace().name}, message_key="teams.not_our_address")
    return _ask(ch, link.team, TeamJoin.LINK, user=user)


def ask(ch, team, user):
    """A signed-in person asks to join a team that allows it."""
    if not team.can_ask:
        if teams.which(user.id, teams.SEE).filter(pk=team.id).exists():
            raise Refused("team_does_not_take_requests", message_key="teams.not_joinable")
        raise NotFound()
    return _ask(ch, team, TeamJoin.ASK, user=user)


def start(request, response, token):
    """Hand a single-use sign-in intent to the provider callback. Even an invented token gets the same response."""
    nonce = secrets.token_urlsafe(24)
    request.session[SESSION_KEY] = nonce
    response.set_signed_cookie(
        SESSION_KEY,
        _hash(token),
        salt=nonce,
        max_age=SIGNIN_SECONDS,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="Lax",
        path="/auth/",
    )
    response["Cache-Control"] = "no-store"
    return response


def without_account(secret, email, display_name):
    """A verified provider address can ask to join, but never receives an account here."""
    return _without_account(_hash(secret), email, display_name) if secret else None


def _without_account(digest, email, display_name):
    email = (email or "").strip().lower()
    if not email or not is_ours(email):
        return None
    with changes.change(None, "team link") as ch:
        link = _find(digest)
        if not _use(link) or User.objects.filter(email__iexact=email).exists():
            return None
        try:
            return _ask(ch, link.team, TeamJoin.LINK, email=email, display_name=display_name[:255])
        except NotFound:  # An exhausted limit is indistinguishable from an ended link.
            return None


def refuse_with_request(request, email, user_data):
    """Only a provider-verified sign-in reaches this hook in Plane's signup check (P1)."""
    nonce = request.session.pop(SESSION_KEY, None) if hasattr(request, "session") else None
    if not nonce:
        return
    digest = request.get_signed_cookie(SESSION_KEY, default=None, salt=nonce, max_age=SIGNIN_SECONDS)
    told = (user_data or {}).get("user", {})
    name = " ".join(f"{told.get('first_name') or ''} {told.get('last_name') or ''}".split())
    if digest and _without_account(digest, email, name):
        raise identity.refusal("JOIN_WAITING", email)


def pending():
    return TeamJoin.objects.filter(state=TeamJoin.WAITING, created_at__gte=timezone.now() - WAITING_FOR)


def clean():
    """The nightly clean removes only undecided requests. Approved invitations still reference their decision."""
    with changes.change(None):
        _expire(TeamJoin.objects.all())


def _expire(rows):
    rows.filter(state=TeamJoin.WAITING, created_at__lt=timezone.now() - WAITING_FOR).delete()


def _ask(ch, team, via, *, user=None, email="", display_name=""):
    if user and TeamMember.objects.filter(team=team, user=user).exists():
        raise Conflict("already_member", message_key="teams.already_member")
    address = user.email if user else email
    same_address = TeamJoin.objects.filter(Q(user__email__iexact=address) | Q(user=None, email__iexact=address))
    _expire(same_address.filter(team=team))
    waiting = same_address.filter(state=TeamJoin.WAITING)
    if existing := waiting.filter(team=team).order_by("user_id").first():
        # The person may have received an account since asking through a provider. Their own signed-in
        # request takes over that row, so it appears in My requests and no second notice goes out.
        if user and not existing.user_id:
            existing.user, existing.email, existing.display_name = user, "", ""
            existing.save(update_fields=["user", "email", "display_name", "updated_at"])
        return existing
    if waiting.filter(created_at__gte=timezone.now() - WAITING_FOR).count() >= MAX_WAITING:
        raise NotFound()
    join = TeamJoin.objects.create(
        team=team, user=user, email=email, display_name=display_name, via=via, state=TeamJoin.WAITING
    )
    _record(ch, "team.join_asked", join)
    _tell_deciders(join)
    return join


# Deciding


def waiting(team):
    return pending().filter(team=team).select_related("user").order_by("created_at", "id")


def mine(user):
    """The caller's own requests that wait."""
    return pending().filter(user=user).select_related("team").order_by("created_at")


def joinable(user):
    """The teams that allow asking and that the person is not in, with what they asked already marked by the view."""
    return Team.objects.filter(can_ask=True).exclude(id__in=TeamMember.objects.filter(user=user).values("team"))


def approve(ch, join):
    """Adds a person with an account to the team. For a person without one, writes an invitation with the team in it,
    which is mailed to them, and tells whoever manages people."""
    _check_waiting(join)
    team = join.team
    user = join.user or User.objects.filter(email__iexact=join.email).first()
    if user and (not user.is_active or user.is_bot):
        raise NotFound()
    if join.via == TeamJoin.LINK and not is_ours(user.email if user else join.email):
        raise Refused("not_our_address", {"organization": the_workspace().name}, message_key="teams.not_our_address")
    if user:
        teams.add_member(ch, team, user)
    else:
        invitations.invite(ch, join.email, {"teams": [team], "team_join": str(join.id)})
        notify.send(
            INVITED_NOTICE,
            access.holders(ORG_PEOPLE_MANAGE, {ORGANIZATION: True}) - {ch.actor.id},
            place=_place(team),
            title_key="teams.join_invited_title",
            text_key="teams.join_invited_text",
            params={"email": join.email, "name": ch.actor.display_name},
        )
    _decide(ch, join, TeamJoin.APPROVED)


def decline(ch, join):
    _check_waiting(join)
    _decide(ch, join, TeamJoin.DECLINED)
    user = join.user or people.active().filter(email__iexact=join.email).first()
    if user:
        notify.send(
            DECLINED_NOTICE,
            [user.id],
            title_key="teams.join_declined_title",
            text_key="teams.join_declined_text",
            params={"team": join.team.name_en or join.team.name_ar},
        )


def _check_waiting(join):
    if join.created_at < timezone.now() - WAITING_FOR:
        raise NotFound()
    if join.state != TeamJoin.WAITING:
        raise Conflict("already_decided", message_key="teams.already_decided")


def _decide(ch, join, state):
    join.state, join.decided_by, join.decided_at = state, ch.actor, timezone.now()
    join.save(update_fields=["state", "decided_by", "decided_at", "updated_at"])
    _record(ch, f"team.join_{state}", join)


def deciders(team):
    """Who decides about joining: its leads, or while it has none the managers of its department, or the org admins
    for a team of the organization."""
    if leads := set(team.members.filter(is_lead=True, user__in=people.active()).values_list("user_id", flat=True)):
        return leads
    if team.department_id:
        return set(access.holders(DEPT_MEMBERS_MANAGE, {DEPARTMENT: team.department_id}))
    return set(access.holders(ORG_GROUPS_MANAGE, {ORGANIZATION: True}))


def _tell_deciders(join):
    team, who = join.team, join.user.display_name if join.user else (join.display_name or join.email)
    notify.send(
        WAITING_NOTICE,
        deciders(team),
        place=_place(team),
        title_key="teams.join_waiting_title",
        text_key="teams.join_waiting_text",
        params={"name": who, "team": team.name_en or team.name_ar},
        # The team's page, where the request waits.
        open={"type": "team", "id": str(team.id)},
    )


def _place(team):
    return {DEPARTMENT: team.department_id} if team.department_id else None


def _record(ch, action, join):
    about = {"user_id": join.user_id, "email": join.email, "via": join.via}
    ch.audit(action, target_id=join.team_id, department_id=join.team.department_id, after=about)


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()
