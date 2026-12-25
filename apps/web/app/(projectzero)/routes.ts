/** SPDX-License-Identifier: AGPL-3.0-only */

import { layout, route } from "@react-router/dev/routes";
import type { RouteConfigEntry } from "@react-router/dev/routes";

/** Pages that Plane does not have. Naming Plane's own layouts puts a page inside them, see `mergeRoutes`. */
export const projectZeroRoutes: RouteConfigEntry[] = [
  // Old addresses, outside the layouts because those would first ask whether the page may be opened.
  route(":workspaceSlug/settings/meetings", "./(projectzero)/moved/meetings-settings.tsx"),
  // Behind a team's invite link, before or after sign-in.
  layout("./(home)/layout.tsx", [
    route("join/:token", "./(projectzero)/join/page.tsx"),
    // Where a person lets an AI agent in.
    route("connect", "./(projectzero)/connect/page.tsx"),
    // What a form shows to whoever has its link.
    route("f/:key", "./(projectzero)/f/page.tsx"),
  ]),
  layout("./(all)/layout.tsx", [
    layout("./(all)/[workspaceSlug]/layout.tsx", [
      // Without the sidebar, so that there is one thing to look at.
      route(":workspaceSlug/setup", "./(projectzero)/setup/page.tsx"),
      route(":workspaceSlug/welcome", "./(projectzero)/welcome/page.tsx"),
      layout("./(all)/[workspaceSlug]/(projects)/layout.tsx", [
        layout("./(all)/[workspaceSlug]/(projects)/profile/[userId]/layout.tsx", [
          route(":workspaceSlug/profile/:userId/personal-tasks", "./(projectzero)/your-work/personal-tasks/page.tsx"),
          route(":workspaceSlug/profile/:userId/requests", "./(projectzero)/your-work/requests/page.tsx"),
          route(":workspaceSlug/profile/:userId/my-teams", "./(projectzero)/your-work/my-teams/page.tsx"),
          route(":workspaceSlug/profile/:userId/to-resolve", "./(projectzero)/your-work/to-resolve/page.tsx"),
          route(":workspaceSlug/profile/:userId/approvals", "./(projectzero)/your-work/approvals/page.tsx"),
          route(":workspaceSlug/profile/:userId/drafts", "./(projectzero)/your-work/drafts/page.tsx"),
          route(":workspaceSlug/profile/:userId/time", "./(projectzero)/your-work/time/page.tsx"),
          route(":workspaceSlug/profile/:userId/access", "./(projectzero)/your-work/access/page.tsx"),
        ]),
        route(":workspaceSlug/departments/:code", "./(projectzero)/departments/home/page.tsx"),
        route(":workspaceSlug/departments/:code/requests", "./(projectzero)/departments/requests/page.tsx"),
        route(":workspaceSlug/departments/:code/request-types", "./(projectzero)/departments/request-types/page.tsx"),
        route(
          ":workspaceSlug/departments/:code/request-types/:typeId",
          "./(projectzero)/departments/request-types/type/page.tsx"
        ),
        route(":workspaceSlug/item-view/:number", "./(projectzero)/item-view/page.tsx"),
        route(":workspaceSlug/teams", "./(projectzero)/teams/page.tsx"),
        route(":workspaceSlug/help", "./(projectzero)/help/page.tsx"),
        route(":workspaceSlug/help/:article", "./(projectzero)/help/article/page.tsx"),
        route(":workspaceSlug/templates", "./(projectzero)/templates/page.tsx"),
        route(":workspaceSlug/projects/overview", "./(projectzero)/projects-overview/page.tsx"),
        layout("./(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/layout.tsx", [
          route(":workspaceSlug/projects/:projectId/reports", "./(projectzero)/reports/page.tsx"),
          route(":workspaceSlug/projects/:projectId/reports/new", "./(projectzero)/reports/new/page.tsx"),
        ]),
        route(":workspaceSlug/clients", "./(projectzero)/clients/page.tsx"),
        route(":workspaceSlug/clients/:clientId", "./(projectzero)/clients/client/page.tsx"),
        route(":workspaceSlug/templates/:templateId/many", "./(projectzero)/templates/many/page.tsx"),
        route(":workspaceSlug/templates/runs/:runId", "./(projectzero)/templates/runs/page.tsx"),
        route(":workspaceSlug/templates/:templateId", "./(projectzero)/templates/template/page.tsx"),
        route(":workspaceSlug/teams/:teamId", "./(projectzero)/teams/team/page.tsx"),
        route(":workspaceSlug/meetings", "./(projectzero)/meetings/page.tsx"),
        route(":workspaceSlug/automations", "./(projectzero)/automations/page.tsx"),
        route(":workspaceSlug/automations/connections", "./(projectzero)/automations/connections/page.tsx"),
        route(":workspaceSlug/automations/repeating", "./(projectzero)/automations/repeating/page.tsx"),
        route(":workspaceSlug/approvals/:approvalId", "./(projectzero)/approvals/page.tsx"),
        route(":workspaceSlug/docs", "./(projectzero)/docs/page.tsx"),
        route(":workspaceSlug/dashboards", "./(projectzero)/dashboards/page.tsx"),
        route(":workspaceSlug/dashboards/:dashboardId", "./(projectzero)/dashboards/dashboard/page.tsx"),
        route(":workspaceSlug/forms", "./(projectzero)/forms/page.tsx"),
        route(":workspaceSlug/forms/:formId", "./(projectzero)/forms/form/page.tsx"),
      ]),
      route(":workspaceSlug/automations/:automationId", "./(projectzero)/automations/automation/page.tsx"),
      layout("./(all)/[workspaceSlug]/(settings)/layout.tsx", [
        // Not only for those who open the settings of the organization: whoever may make a token may read this.
        route(":workspaceSlug/settings/api-reference/:operationId?", "./(projectzero)/settings/api-reference/page.tsx"),
        layout("./(all)/[workspaceSlug]/(settings)/settings/(workspace)/layout.tsx", [
          route(":workspaceSlug/settings/departments", "./(projectzero)/settings/departments/page.tsx"),
          route(
            ":workspaceSlug/settings/departments/:departmentId/:tab?",
            "./(projectzero)/settings/departments/department/page.tsx"
          ),
          route(":workspaceSlug/settings/statuses", "./(projectzero)/settings/statuses/page.tsx"),
          route(":workspaceSlug/settings/labels", "./(projectzero)/settings/labels/page.tsx"),
          route(":workspaceSlug/settings/roles", "./(projectzero)/settings/roles/page.tsx"),
          route(":workspaceSlug/settings/sign-in", "./(projectzero)/settings/sign-in/page.tsx"),
          route(":workspaceSlug/settings/email", "./(projectzero)/settings/email/page.tsx"),
          route(":workspaceSlug/settings/ai", "./(projectzero)/settings/ai/page.tsx"),
          route(":workspaceSlug/settings/connected-apps", "./(projectzero)/settings/connected-apps/page.tsx"),
          route(":workspaceSlug/settings/automations", "./(projectzero)/settings/automations/page.tsx"),
          route(
            ":workspaceSlug/settings/connected-apps/calendly",
            "./(projectzero)/settings/connected-apps/calendly/page.tsx"
          ),
          route(":workspaceSlug/settings/audit-log", "./(projectzero)/settings/audit-log/page.tsx"),
          route(":workspaceSlug/settings/emergency-access", "./(projectzero)/settings/emergency-access/page.tsx"),
          route(":workspaceSlug/settings/api", "./(projectzero)/settings/api/page.tsx"),
          route(":workspaceSlug/settings/api/:accountId", "./(projectzero)/settings/api/account/page.tsx"),
          route(":workspaceSlug/settings/server", "./(projectzero)/settings/server/page.tsx"),
          route(":workspaceSlug/settings/jobs", "./(projectzero)/settings/jobs/page.tsx"),
        ]),
        layout("./(all)/[workspaceSlug]/(settings)/settings/projects/layout.tsx", [
          layout("./(all)/[workspaceSlug]/(settings)/settings/projects/[projectId]/layout.tsx", [
            route(
              ":workspaceSlug/settings/projects/:projectId/custom-fields",
              "./(projectzero)/settings/projects/custom-fields/page.tsx"
            ),
            route(
              ":workspaceSlug/settings/projects/:projectId/work-item-types",
              "./(projectzero)/settings/projects/work-item-types/page.tsx"
            ),
            route(
              ":workspaceSlug/settings/projects/:projectId/features/time-tracking",
              "./(projectzero)/settings/projects/time-tracking/page.tsx"
            ),
          ]),
        ]),
      ]),
    ]),
  ]),
];
