# SPDX-License-Identifier: AGPL-3.0-only

"""Who sees and who changes a dashboard. A dashboard gives nobody access to anything, so no `reach` provider is
registered: whoever looks at it sees the numbers of what they may open themselves."""

from django.db.models import Q

from orgdesk.core import i18n
from orgdesk.core.errors import NotFound
from orgdesk.core.permissions import ORG_SETTINGS_MANAGE, ORGANIZATION
from orgdesk.ins.dashboard_models import Dashboard
from orgdesk.org import access, audience
from orgdesk.org.access import usage

MOST_CARDS = 30


def visible_to(user_id):
    """The person's own dashboards and those shared with them to view or to edit."""
    audiences = audience.audiences_of(user_id)
    return Dashboard.objects.filter(Q(owner=user_id) | Q(view_audience__in=audiences) | Q(edit_audience__in=audiences))


def get_for(user_id, dashboard_id, *, lock=False):
    """With its owner. One the person may not see does not exist for them."""
    rows = visible_to(user_id).select_related("owner")
    if lock:
        rows = rows.select_for_update(of=("self",))
    if found := rows.filter(id=dashboard_id).first():
        return found
    raise NotFound()


def can_edit(user_id, dashboard):
    return dashboard.owner_id == user_id or dashboard.edit_audience_id in audience.audiences_of(user_id)


def owner_gone(dashboard):
    return dashboard.owner is None or not dashboard.owner.is_active


def may_take_over(user_id, dashboard):
    """Deleting it, handing it over and sharing it are its owner's. When the owner has left, whoever manages the
    organization's settings may delete it or become its owner."""
    return owner_gone(dashboard) and access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})


def share(dashboard, view, edit):
    """Inside `changes.change`, because audiences are written there. Saved by the caller."""
    dashboard.view_audience = audience.make(view) if view else None
    dashboard.edit_audience = audience.make(edit) if edit else None


@usage.register_source
def _uses(team):
    """One line for each of the two lists. Which dashboards they are is for those who see them."""
    for name in ("view", "edit"):
        if Dashboard.objects.filter(**{f"{name}_audience__entries__team": team}).exists():
            yield {"kind": "dashboard", "place": {ORGANIZATION: True}, "role": i18n.t(f"dashboards.team_can.{name}")}
