# SPDX-License-Identifier: AGPL-3.0-only

"""What the route gate does with each address of Plane.

Grouped by Plane's URL files. After merging a Plane release, `test_gate_decisions.py` names every address and
method that is new or gone. What is missing here is closed.

Kinds:
    open       no sign-in needed
    signed_in  needs a session; Plane's own checks decide the rest
    project    names a project: needs an active membership in it, and level 15 to change anything
    od         our own view, which declares its `access_rule` (see `orgdesk.core.routing`)
    console    needs an instance admin
    disabled   always "not found" (see `orgdesk.org.gate.disabled`)
"""

from typing import NamedTuple

from orgdesk.core import routing
from orgdesk.org.gate.disabled import DISABLED, DISABLED_PREFIXES, P, W


class Decision(NamedTuple):
    kind: str
    # The answer holds content or counts, so the canary sweep calls it as every kind of person.
    returns_data: bool = False
    # Stores only the caller's own state, so a viewer may use it.
    write_exempt: bool = False
    # A permission from the catalogue that the caller also needs.
    permission: str | None = None
    # Keys taken out of the body, and keys set in it, before Plane reads it.
    strip_keys: tuple = ()
    force_keys: dict | None = None
    audit: str | None = None
    ai_assisted: bool = False


# Route -> {method: Decision}
DECISIONS = {}


def _add(kind, prefix, routes, **flags):
    for route, methods in routes.items():
        by_method = DECISIONS.setdefault(prefix + route, {})
        for method in methods.split():
            if method in by_method:
                raise ValueError(f"{method} {prefix + route} has two decisions")
            by_method[method] = Decision(kind, **{"returns_data": method == "GET", **flags})


def decision_for(route, method):
    """The decision for a matched route pattern, or None if nobody has written one."""
    method = "GET" if method == "HEAD" else method
    if route in routing.DECLARED:
        return Decision("od", **routing.DECLARED[route])
    if route.startswith(DISABLED_PREFIXES):
        return Decision("disabled")
    return DECISIONS.get(route, {}).get(method)


for _routes in DISABLED.values():
    _add("disabled", "", _routes, returns_data=False)

# plane/app/urls/analytic.py
_add(
    "signed_in",
    W,
    {
        "project-stats/": "GET",
        "advance-analytics/": "GET",
        "advance-analytics-stats/": "GET",
        "advance-analytics-charts/": "GET",
    },
)
_add(
    "project",
    P,
    {
        "advance-analytics/": "GET",
        "advance-analytics-stats/": "GET",
        "advance-analytics-charts/": "GET",
    },
)

# plane/app/urls/asset.py
_add("open", "api/assets/v2/static/", {"<uuid:asset_id>/": "GET"})
_add("signed_in", "api/assets/v2/user-assets/", {"": "POST", "<uuid:asset_id>/": "PATCH DELETE"})
_add(
    "signed_in",
    "api/assets/v2/workspaces/<str:slug>/",
    {
        "": "POST",
        "<uuid:asset_id>/": "GET PATCH DELETE",
        "restore/<uuid:asset_id>/": "POST",
        "check/<uuid:asset_id>/": "GET",
        "duplicate-assets/<uuid:asset_id>/": "POST",
        "download/<uuid:asset_id>/": "GET",
    },
)
_add(
    "project",
    "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/",
    {
        "": "POST",
        "<uuid:pk>/": "GET PATCH DELETE",
        "<uuid:entity_id>/bulk/": "POST",
        "download/<uuid:asset_id>/": "GET",
        "issues/<uuid:issue_id>/attachments/": "GET POST",
        "issues/<uuid:issue_id>/attachments/<uuid:pk>/": "GET PATCH DELETE",
    },
)

# plane/app/urls/cycle.py
_add(
    "project",
    P,
    {
        "cycles/": "GET POST",
        "cycles/<uuid:pk>/": "GET PATCH DELETE",
        "cycles/<uuid:cycle_id>/cycle-issues/": "GET POST",
        "cycles/<uuid:cycle_id>/cycle-issues/<uuid:issue_id>/": "DELETE",
        "cycles/date-check/": "POST",
        "cycles/<uuid:cycle_id>/transfer-issues/": "POST",
        "cycles/<uuid:cycle_id>/archive/": "POST DELETE",
        "archived-cycles/": "GET",
        "archived-cycles/<uuid:pk>/": "GET",
        "cycles/<uuid:cycle_id>/progress/": "GET",
        "cycles/<uuid:cycle_id>/analytics/": "GET",
    },
)
_add(
    "project",
    P,
    {
        "user-favorite-cycles/": "POST",
        "user-favorite-cycles/<uuid:cycle_id>/": "DELETE",
        "cycles/<uuid:cycle_id>/user-properties/": "GET PATCH",
    },
    write_exempt=True,
)

# plane/app/urls/estimate.py
_add(
    "project",
    P,
    {
        "estimates/": "GET POST",
        "estimates/<uuid:estimate_id>/": "GET PATCH DELETE",
        "estimates/<uuid:estimate_id>/estimate-points/": "POST",
        "estimates/<uuid:estimate_id>/estimate-points/<estimate_point_id>/": "PATCH DELETE",
    },
)

# plane/app/urls/exporter.py
_add("signed_in", W, {"export-issues/": "GET"})
_add("signed_in", W, {"export-issues/": "POST"}, audit="export.requested")

# plane/app/urls/intake.py
_add(
    "project",
    P,
    {
        "inbox-issues/": "GET POST",
        "inbox-issues/<uuid:pk>/": "GET PATCH",
        "intake-work-items/<uuid:work_item_id>/description-versions/": "GET",
        "intake-work-items/<uuid:work_item_id>/description-versions/<uuid:pk>/": "GET",
    },
)

# plane/app/urls/intake.py and issue.py: every way to delete a work item.
_add(
    "project",
    P,
    {"issues/<uuid:pk>/": "DELETE", "bulk-delete-issues/": "DELETE", "inbox-issues/<uuid:pk>/": "DELETE"},
    audit="work_item.deleted",
)

# plane/app/urls/issue.py
_add(
    "project",
    P,
    {
        "issues/list/": "GET",
        "issues/": "GET POST",
        "issues-detail/": "GET",
        "v2/issues/": "GET",
        "issues/<uuid:pk>/": "GET PATCH",
        "issue-labels/": "GET POST",
        "issue-labels/<uuid:pk>/": "PATCH DELETE",
        "bulk-archive-issues/": "POST",
        "issues/<uuid:issue_id>/sub-issues/": "GET",
        "issues/<uuid:issue_id>/issue-links/": "GET POST",
        "issues/<uuid:issue_id>/issue-links/<uuid:pk>/": "PATCH DELETE",
        "issues/<uuid:issue_id>/history/": "GET",
        "issues/<uuid:issue_id>/comments/": "POST",
        "issues/<uuid:issue_id>/comments/<uuid:pk>/": "PATCH DELETE",
        "issues/<uuid:issue_id>/subscribe/": "GET POST DELETE",
        "issues/<uuid:issue_id>/reactions/": "GET POST",
        "issues/<uuid:issue_id>/reactions/<str:reaction_code>/": "DELETE",
        "comments/<uuid:comment_id>/reactions/": "GET POST",
        "comments/<uuid:comment_id>/reactions/<str:reaction_code>/": "DELETE",
        "archived-issues/": "GET",
        "issues/<uuid:pk>/archive/": "GET POST DELETE",
        "issues/<uuid:issue_id>/issue-relation/": "GET",
        "issues/<uuid:issue_id>/remove-relation/": "POST",
        "deleted-issues/": "GET",
        "issue-dates/": "POST",
        "work-items/<uuid:work_item_id>/description-versions/": "GET",
        "work-items/<uuid:work_item_id>/description-versions/<uuid:pk>/": "GET",
        "issues/<uuid:issue_id>/meta/": "GET",
    },
)
# These answer with other work items, not only with what was sent.
_add(
    "project",
    P,
    {"issues/<uuid:issue_id>/sub-issues/": "POST", "issues/<uuid:issue_id>/issue-relation/": "POST"},
    returns_data=True,
)
_add("project", P, {"user-properties/": "GET PATCH"}, write_exempt=True)
_add("project", W, {"work-items/<str:project_identifier>-<str:issue_identifier>/": "GET"})

# plane/app/urls/module.py
_add(
    "project",
    P,
    {
        "modules/": "GET POST",
        "modules/<uuid:pk>/": "GET PATCH DELETE",
        "issues/<uuid:issue_id>/modules/": "POST",
        "modules/<uuid:module_id>/issues/": "GET POST",
        "modules/<uuid:module_id>/issues/<uuid:issue_id>/": "DELETE",
        "modules/<uuid:module_id>/module-links/": "POST",
        "modules/<uuid:module_id>/module-links/<uuid:pk>/": "PATCH DELETE",
        "modules/<uuid:module_id>/archive/": "POST DELETE",
        "archived-modules/": "GET",
        "archived-modules/<uuid:pk>/": "GET",
    },
)
_add(
    "project",
    P,
    {
        "user-favorite-modules/": "POST",
        "user-favorite-modules/<uuid:module_id>/": "DELETE",
        "modules/<uuid:module_id>/user-properties/": "GET PATCH",
    },
    write_exempt=True,
)

# plane/app/urls/notification.py
_add(
    "signed_in",
    W,
    {
        "users/notifications/<uuid:pk>/": "PATCH",
        "users/notifications/<uuid:pk>/read/": "POST DELETE",
        "users/notifications/<uuid:pk>/archive/": "POST DELETE",
        "users/notifications/unread/": "GET",
        "users/notifications/mark-all-read/": "POST",
    },
)
_add("signed_in", "api/users/me/", {"notification-preferences/": "GET PATCH"})

# plane/app/urls/page.py
_add(
    "project",
    P,
    {
        "pages/": "GET POST",
        "pages/<uuid:page_id>/": "GET PATCH DELETE",
        "pages/<uuid:page_id>/archive/": "POST DELETE",
        "pages/<uuid:page_id>/lock/": "POST DELETE",
        "pages/<uuid:page_id>/access/": "POST",
        "pages/<uuid:page_id>/description/": "GET PATCH",
        "pages/<uuid:page_id>/versions/": "GET",
        "pages/<uuid:page_id>/versions/<uuid:pk>/": "GET",
        "pages/<uuid:page_id>/duplicate/": "POST",
    },
)
_add("project", P, {"favorite-pages/<uuid:page_id>/": "POST DELETE"}, write_exempt=True)
# Asked by the live server, with the person's own session.
_add("signed_in", W, {"pages/<uuid:page_id>/live-access/": "GET"})

# plane/app/urls/project.py
_add("signed_in", W, {"projects/": "GET", "projects/details/": "GET", "project-identifiers/": "GET"})
# Every project is secret, whatever the body says.
_add("signed_in", W, {"projects/": "POST"}, force_keys={"network": 0, "guest_view_all_features": True})
_add("project", W, {"projects/<uuid:pk>/": "GET"})
_add(
    "project",
    W,
    {"projects/<uuid:pk>/": "PATCH"},
    permission="project.manage",
    strip_keys=("network", "guest_view_all_features"),
    audit="project.settings_changed",
)
_add("project", W, {"projects/<uuid:pk>/": "DELETE"}, permission="project.manage", audit="project.deleted")
_add("project", P, {"archive/": "POST DELETE"}, permission="project.manage")
_add(
    "project",
    P,
    {"members/": "GET POST", "members/<uuid:pk>/": "GET PATCH DELETE", "project-members/me/": "GET"},
)
_add("project", P, {"preferences/member/<uuid:member_id>/": "GET PATCH"}, write_exempt=True)
_add("signed_in", W, {"user-favorite-projects/": "GET POST"})
_add("project", W, {"user-favorite-projects/<uuid:project_id>/": "DELETE"}, write_exempt=True)
_add("signed_in", "api/users/me/workspaces/<str:slug>/", {"project-roles/": "GET"})

# plane/app/urls/search.py
_add("signed_in", W, {"search/": "GET", "entity-search/": "GET"})
_add("project", P, {"search-issues/": "GET"})

# plane/app/urls/state.py
_add(
    "project",
    P,
    {
        "states/": "GET POST",
        "states/<uuid:pk>/": "GET PATCH DELETE",
        "states/<uuid:pk>/mark-default/": "POST",
        "intake-state/": "GET",
    },
)

# plane/app/urls/timezone.py
_add("open", "api/", {"timezones/": "GET"}, returns_data=False)

# plane/app/urls/user.py
_add(
    "signed_in",
    "api/users/me/",
    {
        "": "GET PATCH",
        "settings/": "GET",
        "profile/": "GET PATCH",
        "accounts/": "GET",
        "instance-admin/": "GET",
        "onboard/": "PATCH",
        "tour-completed/": "PATCH",
        "workspaces/": "GET",
    },
)

# plane/app/urls/views.py
_add("project", P, {"views/": "GET POST", "views/<uuid:pk>/": "GET PATCH DELETE"})
_add(
    "project",
    P,
    {"user-favorite-views/": "POST", "user-favorite-views/<uuid:view_id>/": "DELETE"},
    write_exempt=True,
)
_add("signed_in", W, {"views/": "GET POST", "views/<uuid:pk>/": "GET PATCH DELETE", "issues/": "GET"})

# plane/app/urls/workspace.py
_add("signed_in", "api/users/", {"last-visited-workspace/": "GET"})
_add(
    "signed_in",
    W,
    {
        "": "GET PATCH",
        "invitations/": "GET POST",
        "invitations/<uuid:pk>/": "PATCH DELETE",
        "members/": "GET",
        "members/<uuid:pk>/": "PATCH DELETE",
        "workspace-members/me/": "GET",
        "workspace-views/": "POST",
        "user-stats/<uuid:user_id>/": "GET",
        "user-activity/<uuid:user_id>/": "GET",
        "user-profile/<uuid:user_id>/": "GET",
        "user-issues/<uuid:user_id>/": "GET",
        "labels/": "GET",
        "user-properties/": "GET PATCH",
        "states/": "GET",
        "estimates/": "GET",
        "modules/": "GET",
        "cycles/": "GET",
        "user-favorites/": "GET POST",
        "user-favorites/<uuid:favorite_id>/": "PATCH DELETE",
        "user-favorites/<uuid:favorite_id>/group/": "GET",
        "draft-issues/": "GET POST",
        "draft-issues/<uuid:pk>/": "GET PATCH DELETE",
        "draft-to-issue/<uuid:draft_id>/": "POST",
        "quick-links/": "GET POST",
        "quick-links/<uuid:pk>/": "PATCH DELETE",
        "home-preferences/": "GET",
        "home-preferences/<str:key>/": "PATCH",
        "recent-visits/": "GET",
        "stickies/": "GET POST",
        "stickies/<uuid:pk>/": "PATCH DELETE",
        "sidebar-preferences/": "GET PATCH",
    },
)
# The answer is a file with the person's activity.
_add("signed_in", W, {"user-activity/<uuid:user_id>/export/": "POST"}, returns_data=True, audit="export.requested")

# plane/license/urls.py
_add("open", "api/instances/", {"admins/sign-in/": "POST", "admins/sign-up/": "POST"})
_add(
    "console",
    "api/instances/",
    {
        "admins/": "GET",
        "admins/me/": "GET",
        "admins/sign-out/": "POST",
        "configurations/": "GET",
        "configurations/disable-email-feature/": "DELETE",
        "email-credentials-check/": "POST",
        "workspaces/": "GET",
    },
)
_add("console", "api/instances/", {"configurations/": "PATCH"}, audit="instance.configuration_changed")

# plane/authentication/urls.py
_add(
    "open",
    "auth/",
    {
        "sign-in/": "POST",
        "sign-up/": "POST",
        "sign-out/": "POST",
        "get-csrf-token/": "GET",
        "google/": "GET",
        "google/callback/": "GET",
        "email-check/": "POST",
        "forgot-password/": "POST",
        "reset-password/<uidb64>/<token>/": "POST",
    },
    returns_data=False,
)
_add("signed_in", "auth/", {"change-password/": "POST", "set-password/": "POST"})

# plane/web/urls.py: the health check that Plane's containers use, and robots.txt
_add("open", "", {"": "GET", "robots.txt": "GET"}, returns_data=False)
