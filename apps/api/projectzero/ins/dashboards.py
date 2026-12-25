# SPDX-License-Identifier: AGPL-3.0-only

"""Who sees and who changes a dashboard. A dashboard gives nobody access to anything, so no `reach` provider is
registered: whoever looks at it sees the numbers of what they may open themselves."""

import re
from uuid import uuid4

from django.db.models import Q

from projectzero.core import i18n
from projectzero.core.errors import NotFound, Refused
from projectzero.core.permissions import (
    ORG_SETTINGS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_MANAGE,
    PROJECT_READ,
    PROJECT_REPORTS_CREATE,
)
from projectzero.ins import ready_made, spec
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.items.query import tree
from projectzero.org import access, audience, changes, service_accounts
from projectzero.org.access import usage
from plane.db.models import Project

MOST_CARDS = 30
PROJECT_SOURCES = ("work_items", "time_entries", "project_budgets", *spec.HISTORY_SOURCES)
WIDGET = re.compile(r"(?<!\{)\{\{widget:([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})\}\}(?!\})")


def visible_to(user_id):
    """Only managers can recover an old ownerless project report. Source filters never grant access."""
    audiences = audience.audiences_of(user_id)
    shared = Q(owner=user_id) | Q(view_audience__in=audiences) | Q(edit_audience__in=audiences)
    managed = [place[PROJECT] for place in access.places_with(user_id, PROJECT_MANAGE)]
    return Dashboard.objects.filter(
        Q(project=None, ready_made_key=None) & shared
        | Q(project_id__in=managed, owner=None, ready_made_key=None)
        | Q(ready_made_key__in=ready_made.offered(user_id), project=None)
    )


@service_accounts.register_owned("dashboards")
def _own(account_id):
    return Dashboard.objects.filter(owner=account_id).exists()


def selections(dashboards, *, cards=None):
    """Check every positive selection, including projects the editor can no longer open."""
    selected = {page.id: tree.selected_projects(page.filters) for page in dashboards}
    if cards is None:
        filters = Card.objects.filter(dashboard_id__in=selected, spec__source__in=PROJECT_SOURCES).values_list(
            "dashboard_id", "spec__filters"
        )
    else:
        filters = (
            (card.dashboard_id, card.spec.get("filters"))
            for card in cards
            if card.spec.get("source") in PROJECT_SOURCES
        )
    for page_id, saved in filters:
        selected[page_id].update(tree.selected_projects(saved))
    return selected


def source_projects(user_id, selected):
    """Directory labels reflect only the projects this reader can open."""
    ids = set().union(*selected.values())
    if ids:
        ids.intersection_update(place[PROJECT] for place in access.places_with(user_id, PROJECT_READ))
    names = dict(Project.objects.filter(pk__in=ids).values_list("pk", "name"))
    return {
        page_id: [
            {"id": pk, "label": names[pk]}
            for pk in sorted(choices & names.keys(), key=lambda pk: (names[pk].casefold(), pk))
        ]
        for page_id, choices in selected.items()
    }


def get_for(user_id, dashboard_id, *, lock=False):
    """With its owner. One the person may not see does not exist for them."""
    if dashboard_id in ready_made.IDS.values():
        ready_made.ensure()
    rows = visible_to(user_id).select_related("owner", "project")
    if lock:
        rows = rows.select_for_update(of=("self",))
    if found := rows.filter(id=dashboard_id).first():
        ready_made.localize(found)
        return found
    raise NotFound()


@changes.once_per_request
def _publishable(user_id):
    return {place[PROJECT] for place in access.places_with(user_id, PROJECT_REPORTS_CREATE)}


def shared(dashboard):
    return bool(dashboard.view_audience_id or dashboard.edit_audience_id)


def can_publish(user_id, dashboard, selected=None):
    if dashboard.ready_made_key or dashboard.project_id:
        return False
    if selected is None:
        selected = selections([dashboard])[dashboard.id]
    return selected <= _publishable(user_id)


def can_edit(user_id, dashboard, *, selected=None):
    if dashboard.ready_made_key or dashboard.project_id:
        return False
    if dashboard.owner_id != user_id and dashboard.edit_audience_id not in audience.audiences_of(user_id):
        return False
    return not shared(dashboard) or can_publish(user_id, dashboard, selected)


def check_publication(user_id, dashboard, *, card_spec=None):
    """After the existing scope was checked under lock, also check projects introduced by this edit."""
    if not shared(dashboard):
        return
    if card_spec is not None:
        if card_spec.get("source") not in PROJECT_SOURCES:
            return
        if tree.selected_projects(card_spec.get("filters")) <= _publishable(user_id):
            return
    elif can_publish(user_id, dashboard):
        return
    raise Refused("view_only", message_key="dashboards.view_only")


def owner_gone(dashboard):
    if dashboard.project_id or dashboard.ready_made_key:
        return False
    return dashboard.owner is None or not dashboard.owner.is_active


def may_take_over(user_id, dashboard):
    """Deleting it, handing it over and sharing it are its owner's. When the owner has left, whoever manages the
    organization's settings may delete it or become its owner."""
    return owner_gone(dashboard) and access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})


def copy_to(source, user, names):
    """Copy definitions under the source lock, never its grants, project membership or computed results."""
    dashboard = Dashboard.objects.create(
        owner=user,
        description=source.description,
        name_en=names["en"] if names else source.name_en,
        name_ar=names["ar"] if names else source.name_ar,
        filters=source.filters,
    )
    cards = sorted(source.cards.all(), key=lambda card: (card.created_at, card.id))
    ids = {str(card.id): uuid4() for card in cards}

    def reference(match):
        target = ids.get(match[1].lower())
        return "{{widget:" + str(target) + "}}" if target else match[0]

    copies = []
    for card in cards:
        body = card.spec
        if card.kind == "group":
            body = {"members": [str(ids[member]) for member in body["members"] if member in ids]}
        elif card.kind == "text":
            body = {"text": WIDGET.sub(reference, body["text"])}
        copies.append(
            Card(
                id=ids[str(card.id)],
                dashboard=dashboard,
                kind=card.kind,
                title=card.title,
                spec=body,
                layout=card.layout,
            )
        )
    Card.objects.bulk_create(copies)
    return dashboard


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
