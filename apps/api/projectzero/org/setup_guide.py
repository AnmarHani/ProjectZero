# SPDX-License-Identifier: AGPL-3.0-only

"""How far the setup guide is. Owners and admins share it, and each sees the steps they may do.

A step is done when somebody finished it in the guide, or when what it is for is there already. So an organization that
was set up without the guide is not asked for what it has.
"""

from collections.abc import Callable
from contextlib import contextmanager
from typing import NamedTuple

from django.db import transaction

from projectzero.core import branding, hooks
from projectzero.core import permissions as p
from projectzero.core.errors import Invalid
from projectzero.core.models import OrgSettings
from projectzero.org import access, emergency_account, people
from projectzero.org.models import Department, Team
from plane.license.utils.instance_value import get_configuration_value, get_email_configuration

DONE, SKIPPED = "done", "skipped"
PROVIDERS = ("GOOGLE", "GITHUB", "GITLAB", "GITEA")


def _has_provider():
    keys = [{"key": f"IS_{name}_ENABLED", "default": "0"} for name in PROVIDERS]
    return "1" in get_configuration_value(keys)


class Step(NamedTuple):
    permission: str
    is_there: Callable[[], bool]


STEPS = {
    "look": Step(p.ORG_SETTINGS_MANAGE, lambda: branding.current().version > 0),
    "language": Step(p.ORG_SETTINGS_MANAGE, lambda: OrgSettings.get().working_days_confirmed_at is not None),
    "people": Step(p.ORG_PEOPLE_MANAGE, lambda: people.active().count() > 1),
    "departments": Step(p.ORG_DEPARTMENTS_MANAGE, Department.objects.exists),
    "teams": Step(p.ORG_GROUPS_MANAGE, Team.objects.exists),
    "sign_in": Step(p.ORG_SIGNIN_MANAGE, _has_provider),
    "email": Step(p.ORG_EMAIL_MANAGE, lambda: bool(get_email_configuration()[0])),
    "ai": Step(p.ORG_AI_MANAGE, lambda: hooks.call("ai_is_connected", default=False)),
    "example": Step(p.ORG_SETTINGS_MANAGE, lambda: "example" in saved()),
    "way_back": Step(p.ORG_ADMINS_MANAGE, emergency_account.exists),
}


def saved():
    return OrgSettings.get().setup


def shown(user_id):
    """`{"steps": [{"key", "state"}], "hidden"}`, where the state is "done", "skipped" or None."""
    known = saved()
    steps = [key for key, step in STEPS.items() if access.can(user_id, step.permission, {p.ORGANIZATION: True})]
    return {
        "steps": [{"key": key, "state": _state(key, known)} for key in steps],
        # Nobody is reminded of the steps on Home any more. The guide itself stays.
        "hidden": bool(known.get("hidden")),
    }


def _state(key, known):
    said = known.get("steps", {}).get(key)
    return DONE if said == DONE or STEPS[key].is_there() else said


def mark(user_id, *, step=None, state=None, hidden=None):
    if step and (step not in STEPS or not access.can(user_id, STEPS[step].permission, {p.ORGANIZATION: True})):
        raise Invalid()
    with change() as known:
        # Looking at a step again and skipping it does not undo it.
        if step and known.setdefault("steps", {}).get(step) != DONE:
            known["steps"][step] = state
        if hidden is not None:
            known["hidden"] = hidden


@contextmanager
def change():
    """`with change() as known:` changes what the guide remembers. Admins who do it at once lose nothing."""
    with transaction.atomic():
        row = OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)
        yield row.setup
        row.save(update_fields=["setup", "updated_at"])
