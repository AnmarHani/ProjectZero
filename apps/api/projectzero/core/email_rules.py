# SPDX-License-Identifier: AGPL-3.0-only

"""Which notices also go by email.

For every kind an org admin says whether the email is off, optional or required. People choose among the optional ones.
Every email that tells somebody something asks `goes` first. The emails in `ALWAYS` answer a person who waits for them,
for example with a link for a new password, so nobody can switch them off.
"""

from django.db import transaction

from projectzero.core import audit, i18n, notify
from projectzero.core.errors import Invalid
from projectzero.core.notify_models import EmailRule, NotifyPref
from plane.db.models import UserNotificationPreference

State = EmailRule.State

# Plane's emails about work items, and its own field for a person's choice.
ITEM_FIELDS = {
    "item.mention": "mention",
    "item.comment": "comment",
    "item.status": "state_change",
    "item.done": "issue_completed",
    "item.changed": "property_change",
}
PROJECT_ADDED = "project.added"
ALWAYS = ("account.invitation", "account.password", "account.address", "account.export", "forms.copy")
# In the order in which they are shown. The part of a kind before the dot gives its group.
GROUPS = {
    "items": ("item", "project", "import"),
    "requests": ("request", "team_work"),
    "personal": ("personal_task",),
    "meetings": ("meetings",),
    "automations": ("template", "auto"),
    "teams": ("team",),
    "forms": ("forms",),
    "access": ("access", "places", "org", "signin", "token", "service_account", "emergency_access", "server"),
    "account": ("account",),
}

audit.register_action("email.kinds_changed", "organization", keys=("emails",))


def kinds():
    """Every kind that can go by email, by group."""
    names = [*ITEM_FIELDS, PROJECT_ADDED, *notify.KINDS, *ALWAYS]
    return {group: [name for name in names if name.split(".")[0] in parts] for group, parts in GROUPS.items()}


def label(kind, locale=None):
    known = notify.KINDS.get(kind)
    return i18n.t(known.label_key if known and known.label_key else f"email_kinds.{kind}", locale)


def _default(kind):
    known = notify.KINDS.get(kind)
    return State.REQUIRED if known and known.needs_action else State.OPTIONAL


def states():
    """The state of each kind that can be changed."""
    saved = dict(EmailRule.objects.values_list("kind", "state"))
    return {name: saved.get(name) or _default(name) for name in [*ITEM_FIELDS, PROJECT_ADDED, *notify.KINDS]}


def state(kind):
    return EmailRule.objects.filter(kind=kind).values_list("state", flat=True).first() or _default(kind)


def goes(state, wanted):
    return state == State.REQUIRED or (state == State.OPTIONAL and wanted)


def reaches(kind, user_id):
    """Whether this person gets an email of this kind, for the emails that `notify.send` does not send."""
    refused = NotifyPref.objects.filter(user_id=user_id, kind=kind, email=False).exists()
    return goes(state(kind), not refused)


def item_choices(user_id):
    """What Plane asks before it emails about a work item: its own row, with the rules of the organization in it."""
    choices, now = UserNotificationPreference.objects.filter(user_id=user_id).first(), states()
    if choices is None:  # A service account, which has none and gets no email.
        return UserNotificationPreference(**dict.fromkeys(ITEM_FIELDS.values(), False))
    for kind, field in ITEM_FIELDS.items():
        setattr(choices, field, goes(now[kind], getattr(choices, field)))
    return choices


def save(actor, wanted):
    """`wanted` is `{kind: state}`. What is left out stays as it is."""
    with transaction.atomic():
        before = states()
        for kind in wanted:
            if kind not in before:
                raise Invalid("unknown_kind", {"kind": kind}, message_key="email_kinds.unknown")
        changed = {kind: state for kind, state in wanted.items() if before[kind] != state}
        for kind, state in changed.items():
            EmailRule.objects.update_or_create(kind=kind, defaults={"state": state})
        if changed:
            audit.record(
                "email.kinds_changed",
                actor=actor,
                before={"emails": [f"{kind}: {before[kind]}" for kind in changed]},
                after={"emails": [f"{kind}: {state}" for kind, state in changed.items()]},
            )
