/** SPDX-License-Identifier: AGPL-3.0-only */

import { layout, route } from "@react-router/dev/routes";
import type { RouteConfigEntry } from "@react-router/dev/routes";

/** Pages that Plane does not have. Naming Plane's own layouts puts a page inside them, see `mergeRoutes`. */
export const orgdeskRoutes: RouteConfigEntry[] = [
  // Behind a team's invite link, before or after sign-in.
  layout("./(home)/layout.tsx", [route("join/:token", "./(orgdesk)/join/page.tsx")]),
  layout("./(all)/layout.tsx", [
    layout("./(all)/[workspaceSlug]/layout.tsx", [
      layout("./(all)/[workspaceSlug]/(projects)/layout.tsx", [
        layout("./(all)/[workspaceSlug]/(projects)/profile/[userId]/layout.tsx", [
          route(":workspaceSlug/profile/:userId/personal-tasks", "./(orgdesk)/your-work/personal-tasks/page.tsx"),
          route(":workspaceSlug/profile/:userId/requests", "./(orgdesk)/your-work/requests/page.tsx"),
          route(":workspaceSlug/profile/:userId/to-resolve", "./(orgdesk)/your-work/to-resolve/page.tsx"),
          route(":workspaceSlug/profile/:userId/approvals", "./(orgdesk)/your-work/approvals/page.tsx"),
          route(":workspaceSlug/profile/:userId/drafts", "./(orgdesk)/your-work/drafts/page.tsx"),
          route(":workspaceSlug/profile/:userId/time", "./(orgdesk)/your-work/time/page.tsx"),
        ]),
        route(":workspaceSlug/departments/:code", "./(orgdesk)/departments/home/page.tsx"),
        route(":workspaceSlug/departments/:code/request-types", "./(orgdesk)/departments/request-types/page.tsx"),
        route(
          ":workspaceSlug/departments/:code/request-types/:typeId",
          "./(orgdesk)/departments/request-types/type/page.tsx"
        ),
        route(":workspaceSlug/item-view/:number", "./(orgdesk)/item-view/page.tsx"),
        route(":workspaceSlug/teams", "./(orgdesk)/teams/page.tsx"),
        route(":workspaceSlug/templates", "./(orgdesk)/templates/page.tsx"),
        route(":workspaceSlug/templates/:templateId", "./(orgdesk)/templates/template/page.tsx"),
        route(":workspaceSlug/teams/:teamId", "./(orgdesk)/teams/team/page.tsx"),
        route(":workspaceSlug/dashboards", "./(orgdesk)/dashboards/page.tsx"),
        route(":workspaceSlug/dashboards/:dashboardId", "./(orgdesk)/dashboards/dashboard/page.tsx"),
        // For trying the grid of a dashboard by hand. No page links to it.
        route(":workspaceSlug/dashboard-grid", "./(orgdesk)/dashboard-grid/page.tsx"),
      ]),
      layout("./(all)/[workspaceSlug]/(settings)/layout.tsx", [
        layout("./(all)/[workspaceSlug]/(settings)/settings/(workspace)/layout.tsx", [
          route(":workspaceSlug/settings/departments", "./(orgdesk)/settings/departments/page.tsx"),
          route(
            ":workspaceSlug/settings/departments/:departmentId",
            "./(orgdesk)/settings/departments/department/page.tsx"
          ),
          route(":workspaceSlug/settings/roles", "./(orgdesk)/settings/roles/page.tsx"),
          route(":workspaceSlug/settings/sign-in", "./(orgdesk)/settings/sign-in/page.tsx"),
          route(":workspaceSlug/settings/email", "./(orgdesk)/settings/email/page.tsx"),
          route(":workspaceSlug/settings/ai", "./(orgdesk)/settings/ai/page.tsx"),
          route(":workspaceSlug/settings/meetings", "./(orgdesk)/settings/meetings/page.tsx"),
          route(":workspaceSlug/settings/audit-log", "./(orgdesk)/settings/audit-log/page.tsx"),
          route(":workspaceSlug/settings/jobs", "./(orgdesk)/settings/jobs/page.tsx"),
        ]),
        layout("./(all)/[workspaceSlug]/(settings)/settings/projects/layout.tsx", [
          layout("./(all)/[workspaceSlug]/(settings)/settings/projects/[projectId]/layout.tsx", [
            route(
              ":workspaceSlug/settings/projects/:projectId/custom-fields",
              "./(orgdesk)/settings/projects/custom-fields/page.tsx"
            ),
          ]),
        ]),
      ]),
    ]),
  ]),
];
