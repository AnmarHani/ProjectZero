# SPDX-License-Identifier: AGPL-3.0-only

"""Nobody registers without an invitation, and the first sign-in gives what the invitation says.

    with changes.change(request.user) as ch:
        invitation, link = invitations.invite(ch, "sara@example.com", {"manager": omar, "teams": [finance]})

The link holds a secret of which only a hash is stored, so nothing can show it a second time. The secret stands behind
the `#`, which a browser sends to no server, so no server can log it either.

An invitation is worth what its inviter may do. When they may no longer manage people, nobody can register with it
until somebody else renews it.
"""

import hashlib
import secrets
from contextlib import suppress
from datetime import timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Exists, OuterRef, Q, UUIDField
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.dateparse import parse_datetime

from projectzero.core import audit, mail
from projectzero.core.errors import Conflict, NotFound, PzError
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_PEOPLE_MANAGE, ORGANIZATION
from projectzero.org import access, audience, changes, departments, grants, people, teams
from projectzero.org.access import limits, places
from projectzero.org.models import Department, Invitation, Role, Team, TeamJoin
from projectzero.org.projector import WORKSPACE_ROLE
from projectzero.org.workspace import the_workspace
from plane.db.models import Profile, User, Workspace, WorkspaceMemberInvite
from plane.utils.host import base_host
from plane.utils.url import contains_url

KIND = "invitation"
REASON = "invitation"
LISTS = ("teams", "departments", "grants")
NAME_LENGTH = 150

audit.register_action("person.invited", KIND, keys=("expires_at", "manager", *LISTS))
audit.register_action("invitation.cancelled", KIND)
audit.register_action("invitation.accepted", KIND, keys=("user_id", "left_out"))


def open_invitations():
    """Those that somebody can still register with: from whoever manages people, or from the approval of a request to
    join a team, which lets that one person in."""
    approved = TeamJoin.objects.filter(
        id=Cast(KeyTextTransform("team_join", OuterRef("preset")), UUIDField()), state=TeamJoin.APPROVED, user=None
    )
    return (
        Invitation.objects.filter(invite__accepted=False, expires_at__gt=timezone.now())
        .filter(Q(invited_by__in=access.holders(ORG_PEOPLE_MANAGE, {ORGANIZATION: True})) | Exists(approved))
        .select_related("invite", "invited_by")
    )


def invite(ch, email, preset):
    """Invite an address, or renew its invitation. Returns the invitation and its link.

    `preset` may have `manager`, `teams`, `departments`, `grants` as {role, place}, `locale`, and `team_join`, the ID
    of the approved request to join a team that it comes from. What it leaves out stays as it was. The person who
    invites needs the right to give each of them.
    """
    email = email.strip().lower()
    if User.objects.filter(email=email).exists():
        raise Conflict("has_account", {"email": email}, message_key="people.has_account")
    workspace = the_workspace()
    row = WorkspaceMemberInvite.objects.filter(workspace=workspace, email=email).first()
    before = row and Invitation.objects.filter(invite=row).first()
    preset = {**(_load(before.preset) if before else {}), **preset}
    _check(ch.actor, preset)

    row = row or WorkspaceMemberInvite(workspace=workspace, email=email)
    row.role, row.accepted, row.responded_at, row.created_by = WORKSPACE_ROLE, False, None, ch.actor
    row.token = secrets.token_hex(32)  # Plane wants one. It opens nothing and is never sent.
    row.save(disable_auto_set_user=True)

    secret = secrets.token_urlsafe(32)
    values = {
        "token_hash": _hash(secret),
        "mailed_hash": "",
        "expires_at": timezone.now() + timedelta(days=settings.PZ_INVITATION_DAYS),
        "preset": _ids(preset),
        "invited_by": ch.actor,
    }
    invitation, _ = Invitation.objects.update_or_create(invite=row, defaults=values)
    ch.audit("person.invited", target_id=row.id, after={**values["preset"], "expires_at": invitation.expires_at})
    about = {"invitation": str(row.id), "expires_at": invitation.expires_at.isoformat()}
    mail.send(email, KIND, "invitation", about, locale=preset.get("locale"))
    return invitation, _link(email, secret)


def cancel(ch, row):
    """`row` is Plane's."""
    ch.audit("invitation.cancelled", target_id=row.id)
    row.delete(soft=False)


def may_register(email, secret=None, sso=False):
    """Whether somebody without an account may make one. With `sso`, a provider vouches for the address.
    Otherwise it takes the secret of the invitation."""
    invitation = open_invitations().filter(invite__email=email).first()
    if sso:
        return invitation is not None
    given = _hash(secret or "")
    known = (invitation.token_hash, invitation.mailed_hash) if invitation else ("", "")
    return any([constant_time_compare(given, each) for each in known])


def must_sign_in(user, email, secret):
    """Whether the forms treat an address as one with an account. Only who holds its invitation learns that it has
    none."""
    return user is not None or not may_register(email, secret=str(secret or ""))


def on_sign_in(user, is_signup, request):
    """Runs at every sign-in, after the account was made. An open invitation is accepted here, also one that
    an earlier sign-in could not finish with."""
    try:
        workspace = the_workspace()
    except Workspace.DoesNotExist:  # until `pz_bootstrap` has run
        return
    if is_signup:
        _introduce(user, request)
    profile = {"last_workspace_id": workspace.id}
    if invitation := open_invitations().filter(invite__email=user.email).first():
        with changes.change(invitation.invited_by, REASON) as ch:
            # It may have changed while this one waited for its turn.
            if invitation := open_invitations().filter(invite=invitation.pk, invited_by=ch.actor).first():
                _accept(ch, invitation, user)
                profile["language"] = invitation.preset.get("locale") or OrgSettings.get().default_locale
    Profile.objects.update_or_create(user=user, defaults=profile)


def _introduce(user, request):
    """Give a new person the name from the form, or else the one that the provider gave, and the organization's time
    zone. Plane would call them by the first part of their address and show them every time in UTC."""
    typed = " ".join(request.POST.get("name", "").split())[:NAME_LENGTH]
    if typed and not contains_url(typed):
        user.first_name, _, user.last_name = typed.partition(" ")
    if name := f"{user.first_name} {user.last_name}".strip()[:NAME_LENGTH]:
        user.display_name = name
    user.user_timezone = OrgSettings.get().timezone
    user.save(update_fields=["first_name", "last_name", "display_name", "user_timezone"])


def _accept(ch, invitation, user):
    """Give the person what the inviter may still give. The rest is left out and named in the log, so that no change in
    the organization since then keeps anybody from signing in."""
    ch.affected_users.add(user.id)  # the projector lets them into the workspace at once
    wanted, preset, given = invitation.preset, _load(invitation.preset), {kind: [] for kind in LISTS}
    if preset["manager"]:
        with suppress(PzError):
            people.set_manager(ch, user.pz_person, preset["manager"])
            given["manager"] = preset["manager"]
    for kind, service in (("teams", teams), ("departments", departments)):
        for joined in preset[kind]:
            with suppress(PzError):
                service.add_member(ch, joined, user)
                given[kind].append(joined)
    for grant in preset["grants"]:
        with suppress(PzError):
            only_them = audience.make([{"kind": audience.Kind.PERSON, "id": user.id}])
            grants.grant(ch, grant["role"], only_them, grant["place"])
            given["grants"].append(grant)

    given = _ids(given)
    left_out = [each for kind in LISTS for each in wanted[kind] if each not in given[kind]]
    if wanted["manager"] != given["manager"]:
        left_out.append(wanted["manager"])
    WorkspaceMemberInvite.objects.filter(id=invitation.pk).update(accepted=True, responded_at=timezone.now())
    ch.audit("invitation.accepted", target_id=invitation.pk, after={"user_id": user.id, "left_out": left_out})


def _check(actor, preset):
    for grant in preset.get("grants", ()):
        role, place = grant["role"], grant["place"]
        limits.check_grant(actor, role, place)
        if not places.exists(place):
            raise NotFound()
        limits.check_place(role, None, place)
    for joined in (*preset.get("teams", ()), *preset.get("departments", ())):
        limits.check_membership(actor, joined)


def _ids(preset):
    """A preset as it is stored."""
    return {
        "manager": str(preset["manager"].id) if preset.get("manager") else None,
        "teams": [str(team.id) for team in preset.get("teams", ())],
        "departments": [str(department.id) for department in preset.get("departments", ())],
        "grants": [
            {
                "role": str(grant["role"].id),
                "place": {kind: id if id is True else str(id) for kind, id in grant["place"].items()},
            }
            for grant in preset.get("grants", ())
        ],
        "locale": preset.get("locale"),
        "team_join": preset.get("team_join"),
    }


def _load(stored):
    """What is left of a stored preset. Teams, projects and people may be gone since."""
    roles = {str(role.id): role for role in Role.objects.filter(id__in=[grant["role"] for grant in stored["grants"]])}
    given = [(roles.get(grant["role"]), places.given(grant["place"])) for grant in stored["grants"]]
    return {
        "manager": people.active().filter(id=stored["manager"]).first(),
        "teams": list(Team.objects.filter(id__in=stored["teams"])),
        "departments": list(Department.objects.filter(id__in=stored["departments"])),
        "grants": [{"role": role, "place": place} for role, place in given if role and places.exists(place)],
        "locale": stored["locale"],
        "team_join": stored.get("team_join"),
    }


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def _link(email, secret):
    # With the slash, because the web adds one and loses what follows the `#`.
    return f"{base_host(None, is_app=True)}/sign-up/?{urlencode({'email': email})}#invitation={secret}"


def _email(context):
    """What the email shows, with a new secret. None if it was cancelled, renewed or accepted while the email waited."""
    invitation = (
        open_invitations()
        .filter(invite=context["invitation"], expires_at=parse_datetime(context["expires_at"]))
        .first()
    )
    if not invitation:
        return None
    secret = secrets.token_urlsafe(32)
    with changes.automatic():
        Invitation.objects.filter(invite=invitation.pk).update(mailed_hash=_hash(secret))
    until = invitation.expires_at.astimezone(ZoneInfo(OrgSettings.get().timezone))
    return {
        "name": invitation.invited_by.display_name,
        "place": the_workspace().name,
        "until": until.date().isoformat(),
        "url": _link(invitation.invite.email, secret),
    }


mail.register_builder(KIND, _email)
