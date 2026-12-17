# SPDX-License-Identifier: AGPL-3.0-only

"""Addresses of Plane that are switched off: they always answer "not found".

Switched off is not deleted. Plane's code and data stay, so moving a line from here to `decisions.py` brings a
feature back.
"""

W = "api/workspaces/<str:slug>/"
P = W + "projects/<uuid:project_id>/"

DISABLED_PREFIXES = (
    # Plane's API for outside programs. It checks tokens instead of people, past our access rules.
    "api/v1/",
    # Public pages and their sign-in. Everything here is for the organization only.
    "api/public/",
    "auth/spaces/",
)

# Reason -> {route: methods}
DISABLED = {
    "Webhooks and API tokens send or open data outside our access rules": {
        W + "webhooks/": "GET POST PATCH DELETE",
        W + "webhooks/<uuid:pk>/": "GET POST PATCH DELETE",
        W + "webhooks/<uuid:pk>/regenerate/": "POST",
        W + "webhook-logs/<uuid:webhook_id>/": "GET",
        "api/users/api-tokens/": "GET POST PATCH DELETE",
        "api/users/api-tokens/<uuid:pk>/": "GET POST PATCH DELETE",
    },
    "There is one workspace, created at installation": {
        "api/workspaces/": "GET POST",
        W: "PUT DELETE",
        "api/workspace-slug-check/": "GET",
        "api/instances/workspaces/": "POST",
        "api/instances/workspace-slug-check/": "GET",
    },
    "Nothing is published": {
        P + "project-deploy-boards/": "GET POST",
        P + "project-deploy-boards/<uuid:pk>/": "GET PATCH DELETE",
    },
    "People join and leave through invitations and managers, never by themselves": {
        W + "invitations/<uuid:pk>/join/": "GET POST",
        "api/users/me/workspaces/invitations/": "GET POST",
        W + "members/leave/": "POST",
        P + "invitations/": "GET POST",
        P + "invitations/<uuid:pk>/": "GET DELETE",
        "api/users/me/workspaces/<str:slug>/projects/invitations/": "GET POST",
        P + "join/<uuid:pk>/": "GET POST",
        P + "members/leave/": "POST",
        "api/users/me/": "DELETE",
    },
    # Someone who moved their account to a private address could reset the password there after leaving.
    "A person is recognised by their email address, so they cannot change it themselves": {
        "api/users/me/email/generate-code/": "POST",
        "api/users/me/email/": "PATCH",
    },
    "Replaced by our AI settings": {
        W + "ai-assistant/": "POST",
        P + "ai-assistant/": "POST",
    },
    "Sends what people type to an outside service": {
        "api/unsplash/": "GET",
    },
    "Ways to sign in that we do not offer": {
        "auth/magic-generate/": "POST",
        "auth/magic-sign-in/": "POST",
        "auth/magic-sign-up/": "POST",
        "auth/github/": "GET",
        "auth/github/callback/": "GET",
        "auth/gitlab/": "GET",
        "auth/gitlab/callback/": "GET",
        "auth/gitea/": "GET",
        "auth/gitea/callback/": "GET",
    },
    "Uploads from before Plane's current file store, which a new installation never had": {
        W + "file-assets/": "GET POST DELETE",
        "api/workspaces/file-assets/<uuid:workspace_id>/<str:asset_key>/": "GET POST DELETE",
        "api/workspaces/file-assets/<uuid:workspace_id>/<str:asset_key>/restore/": "POST",
        "api/users/file-assets/": "GET POST DELETE",
        "api/users/file-assets/<str:asset_key>/": "GET POST DELETE",
        P + "issues/<uuid:issue_id>/issue-attachments/": "GET POST DELETE",
        P + "issues/<uuid:issue_id>/issue-attachments/<uuid:pk>/": "GET POST DELETE",
    },
    "Whole addresses that no page of Plane calls": {
        W + "analytics/": "GET",
        W + "analytic-view/": "GET POST",
        W + "analytic-view/<uuid:pk>/": "GET PATCH DELETE",
        W + "saved-analytic-view/<uuid:analytic_id>/": "GET",
        W + "export-analytics/": "POST",
        W + "default-analytics/": "GET",
        W + "project-members/": "GET",
        W + "workspace-themes/": "GET POST",
        W + "workspace-themes/<uuid:pk>/": "GET PATCH DELETE",
        P + "project-estimates/": "GET",
        P + "intakes/": "GET POST",
        P + "intakes/<uuid:pk>/": "GET PATCH DELETE",
        P + "intake-issues/": "GET POST",
        P + "intake-issues/<uuid:pk>/": "GET PATCH DELETE",
        P + "inboxes/": "GET POST",
        P + "inboxes/<uuid:pk>/": "GET PATCH DELETE",
        P + "bulk-create-labels/": "POST",
        P + "issues/<uuid:issue_id>/issue-subscribers/": "GET POST",
        P + "issues/<uuid:issue_id>/issue-subscribers/<uuid:subscriber_id>/": "DELETE",
        P + "issues/<uuid:issue_id>/versions/": "GET",
        P + "issues/<uuid:issue_id>/versions/<uuid:pk>/": "GET",
        P + "pages-summary/": "GET",
        P + "project-views/": "POST",
        "api/users/session/": "GET",
        "api/users/me/accounts/<uuid:pk>/": "GET DELETE",
        "api/users/me/activities/": "GET",
        "api/users/me/workspaces/<str:slug>/activity-graph/": "GET",
        "api/users/me/workspaces/<str:slug>/issues-completed-graph/": "GET",
        "api/users/me/workspaces/<str:slug>/dashboard/": "GET",
        "api/instances/admins/session/": "GET",
        "api/instances/admins/sign-up-screen-visited/": "POST",
        "api/instances/admins/<uuid:pk>/": "GET POST DELETE",
    },
    "Methods that no page of Plane uses": {
        "api/assets/v2/workspaces/<str:slug>/": "GET PATCH DELETE",
        "api/assets/v2/workspaces/<str:slug>/<uuid:asset_id>/": "POST",
        "api/assets/v2/user-assets/": "PATCH DELETE",
        "api/assets/v2/user-assets/<uuid:asset_id>/": "POST",
        "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/": "GET PATCH DELETE",
        "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/<uuid:pk>/": "POST",
        "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/": (
            "PATCH DELETE"
        ),
        "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/"
        "<uuid:pk>/": "POST",
        P + "cycles/<uuid:pk>/": "PUT",
        P + "cycles/<uuid:cycle_id>/cycle-issues/<uuid:issue_id>/": "GET PUT PATCH",
        P + "cycles/<uuid:cycle_id>/archive/": "GET",
        P + "archived-cycles/": "POST DELETE",
        P + "archived-cycles/<uuid:pk>/": "POST DELETE",
        P + "user-favorite-cycles/": "GET",
        P + "issues/<uuid:pk>/": "PUT",
        P + "issue-labels/<uuid:pk>/": "GET PUT",
        P + "issues/<uuid:issue_id>/issue-links/<uuid:pk>/": "GET PUT",
        P + "issues/<uuid:issue_id>/comments/": "GET",
        P + "issues/<uuid:issue_id>/comments/<uuid:pk>/": "GET PUT",
        P + "modules/<uuid:pk>/": "PUT",
        P + "modules/<uuid:module_id>/issues/<uuid:issue_id>/": "GET PUT PATCH",
        P + "modules/<uuid:module_id>/module-links/": "GET",
        P + "modules/<uuid:module_id>/module-links/<uuid:pk>/": "GET PUT",
        P + "modules/<uuid:module_id>/archive/": "GET",
        P + "archived-modules/": "POST DELETE",
        P + "archived-modules/<uuid:pk>/": "POST DELETE",
        P + "user-favorite-modules/": "GET",
        P + "views/<uuid:pk>/": "PUT",
        P + "user-favorite-views/": "GET",
        W + "projects/<uuid:pk>/": "PUT",
        W + "project-identifiers/": "DELETE",
        W + "views/<uuid:pk>/": "PUT",
        W + "users/notifications/<uuid:pk>/": "GET DELETE",
        W + "invitations/<uuid:pk>/": "GET",
        W + "members/<uuid:pk>/": "GET",
        W + "user-favorites/": "PATCH DELETE",
        W + "user-favorites/<uuid:favorite_id>/": "GET POST",
        W + "quick-links/<uuid:pk>/": "GET",
        W + "home-preferences/": "PATCH",
        W + "home-preferences/<str:key>/": "GET",
        W + "stickies/<uuid:pk>/": "GET",
        "api/users/me/accounts/": "DELETE",
        "api/instances/admins/": "POST DELETE",
    },
}
