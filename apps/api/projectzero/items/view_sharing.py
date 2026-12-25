# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Sharing a saved filter does not change access to its project or its work items."""

from functools import cached_property

from crum import get_current_user
from django.db.models import Exists, OuterRef, Q
from rest_framework import serializers

from projectzero.core import hooks, i18n
from projectzero.core.errors import Invalid, Refused
from projectzero.core.permissions import ORGANIZATION, PROJECT, PROJECT_VIEWS_MANAGE
from projectzero.items import field_access
from projectzero.items.query import tree
from projectzero.items.view_share_models import ViewShare
from projectzero.org import access, audience, changes, service_accounts
from projectzero.org.access import places, usage
from projectzero.org.views.grants import Entry
from plane.db.models import DraftIssue, IssueView, ProjectMember, WorkspaceMember


@changes.once_per_request
def _publishable(user_id):
    return {place[PROJECT] for place in access.places_with(user_id, PROJECT_VIEWS_MANAGE)}


def visible_to(user_id):
    """A shared view is also subject to membership and Plane's guest restrictions, wherever it is listed."""
    workspace = WorkspaceMember.objects.filter(workspace_id=OuterRef("workspace_id"), member_id=user_id, is_active=True)
    project = ProjectMember.objects.filter(
        project_id=OuterRef("project_id"),
        member_id=user_id,
        is_active=True,
        project__archived_at=None,
        project__in=places.projects(),
    )
    mine = Q(owned_by_id=user_id)
    chosen = ViewShare.objects.filter(audience_id__in=audience.audiences_of(user_id)).values("view_id")
    shared = Q(access=1) | Q(id__in=chosen)
    workspace_guest = Exists(workspace.filter(role=5))
    # An explicit View editor role can carry Plane's guest tier. It never opens a private View or any more tasks.
    project_guest = Exists(
        project.filter(role=5, project__guest_view_all_features=False).exclude(project_id__in=_publishable(user_id))
    )
    return (Q(project=None) & Exists(workspace) & (mine | (shared & ~workspace_guest))) | (
        Exists(project) & (mine | (shared & ~project_guest))
    )


@service_accounts.register_owned("work")
def _own(account_id):
    """The views that it did not share with everybody, and its drafts."""
    views = IssueView.objects.filter(owned_by=account_id).exclude(access=1)
    return views.exists() or DraftIssue.objects.filter(created_by=account_id).exists()


def visible_favorites(user_id):
    """Drop the entire favorite, including any custom label, after access to the saved view ends."""
    views = IssueView.objects.filter(visible_to(user_id))
    return ~Q(entity_type="view") | Q(entity_identifier__in=views.values("pk"))


hooks.register("visible_views", visible_to)
hooks.register("visible_view_favorites", visible_favorites)


SETTINGS = ("filters", "rich_filters", "display_filters", "display_properties", "query")
_DROP = object()


class ViewFields:
    """Keep unavailable conditions in the database without disclosing their values to other readers."""

    def __init__(self, user_id, project_id):
        self.user_id = user_id
        self.project_id = project_id

    @cached_property
    def visible(self):
        if self.project_id:
            return field_access.visible_fields(self.user_id, {PROJECT: self.project_id})
        return field_access.visible_everywhere(self.user_id)

    def _hidden(self, key):
        key = key.removeprefix("-")
        return (
            key.startswith("customproperty_")
            and key.removeprefix("customproperty_").split("__", 1)[0] not in self.visible
        )

    def _read(self, node, *, display, properties=False):
        # Dropping a leaf must also remove empty branches, in particular a NOT with no child.
        if isinstance(node, dict):
            result = {}
            for key, value in node.items():
                # Team uses the custom-column slot in Display. Only the top-level switch is public.
                if properties and key == "customproperty_team" and isinstance(value, bool):
                    result[key] = value
                    continue
                if self._hidden(key):
                    continue
                child = self._read(value, display=display)
                if child is not _DROP:
                    result[key] = child
            return _DROP if node and not result else result
        if isinstance(node, list):
            items = [item for value in node if (item := self._read(value, display=display)) is not _DROP]
            return _DROP if node and not items else items
        if display and isinstance(node, str) and self._hidden(node):
            return _DROP
        return node

    def restrict(self, row):
        """Apply to a serialized row or to a shallow copy of the original settings before a write."""
        limited = False
        for key in SETTINGS:
            if key not in row:
                continue
            value = self._read(row[key], display=key.startswith("display_"), properties=key == "display_properties")
            if value != row[key]:
                row[key] = {} if value is _DROP else value
                limited = True
        return limited

    def check_update(self, view, data):
        # The response must not tell an editor whether a guess about a hidden value was correct.
        if any(key in data for key in SETTINGS if key != "query"):
            if self.restrict({key: getattr(view, key) for key in SETTINGS}):
                raise Refused("view_settings_limited", message_key="views.settings_limited")


class Sharing(serializers.Serializer):
    sharing = serializers.ChoiceField(("private", "everyone", "audience"))
    audience = Entry(many=True, required=False, default=list)

    def validate(self, data):
        entries = data["audience"]
        if (data["sharing"] == "audience") != bool(entries) or any(
            entry["kind"] == audience.Kind.EVERYONE for entry in entries
        ):
            raise serializers.ValidationError("invalid_audience")
        return data


def selection(data, view):
    """A new view is private by default. A partial edit without an access choice leaves the audience alone."""
    if "pz" in data:
        form = Sharing(data=data["pz"])
        if not form.is_valid():
            raise Invalid("invalid_audience", message_key="views.invalid_audience")
        return form.validated_data
    if "access" in data:
        level = serializers.ChoiceField(choices=(0, 1)).run_validation(data["access"])
        if view is not None and level == view.access:
            return None
        return {"sharing": "everyone" if level else "private", "audience": []}
    if view is None:
        return {"sharing": "private", "audience": []}
    return None


def save_choice(view, choice):
    if choice["sharing"] == "audience":
        ViewShare.objects.update_or_create(view=view, defaults={"audience": audience.make(choice["audience"])})
    else:
        ViewShare.objects.filter(view=view).delete()


def selected_projects(view):
    selected = tree.selected_projects(view.filters) | tree.selected_projects(view.rich_filters)
    if view.project_id:
        selected.add(view.project_id)
    return selected


def may_publish(view, user_id):
    return selected_projects(view) <= _publishable(user_id)


def is_shared(view):
    return view.access == 1 or hasattr(view, "pz_share")


def permissions(view, user_id, *, manages):
    mine = view.owned_by_id == user_id
    gone = not view.owned_by.is_active
    cleanup = gone and manages
    shared = is_shared(view)
    projects = selected_projects(view)
    allowed = projects <= _publishable(user_id)
    # Unscoped workspace views keep their existing owner/audience rules.
    editor = view.access == 1 or (bool(projects) and shared)
    return {
        "is_mine": mine,
        "owner_gone": gone,
        "can_publish": mine and allowed and not view.is_locked,
        "can_change": not view.is_locked and (not shared or allowed) and (mine or cleanup or editor),
        "can_delete": mine or cleanup,
    }


CONTROL_KEYS = {"layout", "filters", "grouping", "ordering", "properties", "project"}


def protect_controls(view, user_id, data):
    """Only the creator chooses the temporary changes a reader may make. Layout saves may omit that choice."""
    if "display_filters" not in data:
        return
    display = data["display_filters"]
    if not isinstance(display, dict):
        raise Invalid()
    previous = view.display_filters if view and isinstance(view.display_filters, dict) else {}
    if "pz_controls" not in display:
        if "pz_controls" in previous:
            display["pz_controls"] = previous["pz_controls"]
        return
    controls = display["pz_controls"]
    if not isinstance(controls, list) or any(not isinstance(key, str) or key not in CONTROL_KEYS for key in controls):
        raise Invalid()
    if view and view.owned_by_id != user_id and controls != previous.get("pz_controls", []):
        raise Refused()


def describe(view, rights):
    share = getattr(view, "pz_share", None)
    mode = "everyone" if view.access == 1 else ("audience" if share else "private")
    entries = Entry(share.audience.entries.all(), many=True).data if share and rights["is_mine"] else []
    return {**rights, "sharing": mode, "audience": entries}


@usage.register_source
def _uses(team):
    """A team manager may need to know about the dependency without being allowed to see the view's name."""
    rows = IssueView.objects.filter(pz_share__audience__entries__team=team)
    user = get_current_user()
    if user and user.is_authenticated:
        rows = rows.annotate(can_name=visible_to(user.id))
    for view in rows:
        place = {PROJECT: view.project_id} if view.project_id else {ORGANIZATION: True}
        label = view.name if getattr(view, "can_name", False) else i18n.t("views.shared_view")
        yield {"kind": "view", "place": place, "role": label}
