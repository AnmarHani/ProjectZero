# SPDX-License-Identifier: AGPL-3.0-only

"""Joining a team: by its invite link, or by asking from inside (FR-03.13 to FR-03.16).

    with changes.change(request.user) as ch:
        link, url = team_joins.make_link(ch, team)

Nobody gets in before somebody who chooses the team's members approves: a lead, or while it has none the managers of
its department or the org admins (FR-03.10), which is what `teams.CHOOSE_MEMBERS` says. A person who has no account
yet is known by the address and name that their sign-in provider gave, and gets an ordinary invitation with the team in
it once approved (FR-02).

A link holds a secret of which only a hash is kept, as an invitation does. It works for seven days and only for
addresses of the organization's own domains, and nothing that answers before sign-in names the team (FR-03.15).
"""

import hashlib
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from orgdesk.core import audit, notify
from orgdesk.core.errors import Conflict, NotFound, Refused
from orgdesk.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, ORG_GROUPS_MANAGE, ORG_PEOPLE_MANAGE, ORGANIZATION
from orgdesk.org import access, changes, identity, invitations, teams
from orgdesk.org.models import Provider, Team, TeamJoin, TeamLink, TeamMember
from orgdesk.org.workspace import the_workspace
from plane.db.models import User
from plane.utils.host import base_host

KIND = "team"
LINK_DAYS = 7
# Where the token of a link waits between the page behind it and the end of a sign-in with a provider.
SESSION_KEY = "od_team_link"

WAITING_NOTICE = "team.join_waiting"
INVITED_NOTICE = "team.join_invited"
notify.register_kind(WAITING_NOTICE, about_item=False, needs_action=True, label_key="teams.join_waiting_kind")
notify.register_kind(INVITED_NOTICE, about_item=False)

audit.register_action("team.link_created", KIND, keys=("expires_at",))
audit.register_action("team.link_ended", KIND)
audit.register_action("team.join_asked", KIND, keys=("user_id", "email", "via"))
audit.register_action("team.join_approved", KIND, keys=("user_id", "email", "via"))
audit.register_action("team.join_declined", KIND, keys=("user_id", "email", "via"))


# The link


def make_link(ch, team):
    """A new link for the team. The one it had ends. Returns the row and the address, which is shown once."""
    _end(ch, team)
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
    return TeamLink.objects.filter(team=team, revoked_at=None, expires_at__gt=timezone.now()).first()


def link_of(secret):
    """The link that this secret opens, or None when it never existed, ended or was replaced."""
    if not secret:
        return None
    return (
        TeamLink.objects.filter(token_hash=_hash(secret), revoked_at=None, expires_at__gt=timezone.now())
        .select_related("team")
        .first()
    )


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
    if not (link := link_of(secret)):
        raise NotFound()
    if not is_ours(user.email):
        raise Refused("not_our_address", {"organization": the_workspace().name}, message_key="teams.not_our_address")
    return _ask(ch, link.team, TeamJoin.LINK, user=user)


def ask(ch, team, user):
    """A signed-in person asks to join a team that allows it (FR-03.16)."""
    if not team.can_ask:
        raise NotFound()
    return _ask(ch, team, TeamJoin.ASK, user=user)


def without_account(secret, email, display_name):
    """Somebody without an account used a link and signed in with a provider, which vouched for the address
    (patch P1). They are not let in: their request waits for a decision. Returns it, or None when the link does not
    open anything or the address is not one of the organization's."""
    email = (email or "").strip().lower()
    if not (link := link_of(secret)) or not email or not is_ours(email):
        return None
    if User.objects.filter(email=email).exists():
        return None  # they have an account after all, and use the link after signing in
    with changes.change(None, "team link") as ch:
        return _ask(ch, link.team, TeamJoin.LINK, email=email, display_name=display_name[:255])


def refuse_with_request(request, email, user_data):
    """At the end of a sign-in with a provider by somebody without an account (patch P1). When the browser came from a
    team's link, their request is kept and the sign-in is refused with JOIN_WAITING, so that the page can say that it
    waits for the team's lead. Otherwise nothing happens and the usual refusal follows."""
    secret = request.session.get(SESSION_KEY) if hasattr(request, "session") else None
    told = (user_data or {}).get("user", {})
    name = " ".join(f"{told.get('first_name') or ''} {told.get('last_name') or ''}".split())
    if secret and without_account(secret, email, name):
        request.session.pop(SESSION_KEY, None)
        raise identity.refusal("JOIN_WAITING", email)


def _ask(ch, team, via, *, user=None, email="", display_name=""):
    if user and TeamMember.objects.filter(team=team, user=user).exists():
        raise Conflict("already_member", message_key="teams.already_member")
    found = TeamJoin.objects.filter(team=team, state=TeamJoin.WAITING)
    found = found.filter(user=user) if user else found.filter(user=None, email=email)
    if waiting := found.first():
        return waiting
    try:
        with transaction.atomic():
            join = TeamJoin.objects.create(
                team=team, user=user, email=email, display_name=display_name, via=via, state=TeamJoin.WAITING
            )
    except IntegrityError:  # asked twice at the same moment
        return found.get()
    _record(ch, "team.join_asked", join)
    _tell_deciders(join)
    return join


# Deciding


def waiting(team):
    return (
        TeamJoin.objects.filter(team=team, state=TeamJoin.WAITING).select_related("user").order_by("created_at", "id")
    )


def mine(user):
    """The caller's own requests that wait."""
    return TeamJoin.objects.filter(user=user, state=TeamJoin.WAITING).select_related("team").order_by("created_at")


def joinable(user):
    """The teams that allow asking and that the person is not in, with what they asked already marked by the view."""
    return Team.objects.filter(can_ask=True).exclude(id__in=TeamMember.objects.filter(user=user).values("team"))


def approve(ch, join):
    """Adds a person with an account to the team. For a person without one, writes an invitation with the team in it,
    which is mailed to them, and tells whoever manages people (FR-03.14)."""
    _check_waiting(join)
    team = join.team
    user = join.user or User.objects.filter(email=join.email).first()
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


def _check_waiting(join):
    if join.state != TeamJoin.WAITING:
        raise Conflict("already_decided", message_key="teams.already_decided")


def _decide(ch, join, state):
    join.state, join.decided_by, join.decided_at = state, ch.actor, timezone.now()
    join.save(update_fields=["state", "decided_by", "decided_at", "updated_at"])
    _record(ch, f"team.join_{state}", join)


def deciders(team):
    """Who decides about joining: its leads, or while it has none the managers of its department, or the org admins
    for a team of the organization (FR-03.10)."""
    if leads := set(team.members.filter(is_lead=True).values_list("user_id", flat=True)):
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
        open={"type": "settings", "page": f"departments?team={team.id}"},
    )


def _place(team):
    return {DEPARTMENT: team.department_id} if team.department_id else None


def _record(ch, action, join):
    about = {"user_id": join.user_id, "email": join.email, "via": join.via}
    ch.audit(action, target_id=join.team_id, department_id=join.team.department_id, after=about)


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()
