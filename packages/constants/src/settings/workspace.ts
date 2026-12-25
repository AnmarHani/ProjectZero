/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TProjectZeroSettingsPage, TWorkspaceSettingsItem, TWorkspaceSettingsTabs } from "@plane/types"; // PROJECTZERO-PATCH(W15)
import { EUserWorkspaceRoles } from "@plane/types";

// PROJECTZERO-PATCH(W15) begin: groups that say what is in them, because the menu has twice as many pages as Plane's
export enum WORKSPACE_SETTINGS_CATEGORY {
  ORGANIZATION = "organization",
  WORK_ITEMS = "work_items",
  SERVICES = "services",
  SECURITY = "security",
  DATA = "data",
}

export const WORKSPACE_SETTINGS_CATEGORIES = Object.values(WORKSPACE_SETTINGS_CATEGORY);

export const WORKSPACE_SETTINGS_CATEGORY_LABELS: Record<WORKSPACE_SETTINGS_CATEGORY, string> = {
  [WORKSPACE_SETTINGS_CATEGORY.ORGANIZATION]: "pz-settings:sections.organization",
  [WORKSPACE_SETTINGS_CATEGORY.WORK_ITEMS]: "pz-settings:sections.work_items",
  [WORKSPACE_SETTINGS_CATEGORY.SERVICES]: "pz-settings:sections.services",
  [WORKSPACE_SETTINGS_CATEGORY.SECURITY]: "pz-settings:sections.security",
  [WORKSPACE_SETTINGS_CATEGORY.DATA]: "pz-settings:sections.data",
};

/** Plane's levels open none of these. Our server says who sees them, see `apps/web/projectzero/settings/pages.ts`. */
const projectZeroPage = (key: TProjectZeroSettingsPage): TWorkspaceSettingsItem => ({
  key,
  i18n_label: `pz-settings:pages.${key}`,
  href: `/settings/${key}`,
  access: [],
  // A page can have pages under it, such as one department's settings.
  highlight: (pathname: string, baseUrl: string) => pathname.startsWith(`${baseUrl}/settings/${key}/`),
});
// PROJECTZERO-PATCH(W15) end

export const WORKSPACE_SETTINGS: Record<TWorkspaceSettingsTabs, TWorkspaceSettingsItem> = {
  general: {
    key: "general",
    i18n_label: "workspace_settings.settings.general.title",
    href: `/settings`,
    access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/`,
  },
  members: {
    key: "members",
    i18n_label: "workspace_settings.settings.members.title",
    href: `/settings/members`,
    access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/members/`,
  },
  export: {
    key: "export",
    i18n_label: "workspace_settings.settings.exports.title",
    href: `/settings/exports`,
    access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/exports/`,
  },
  webhooks: {
    key: "webhooks",
    i18n_label: "workspace_settings.settings.webhooks.title",
    href: `/settings/webhooks`,
    access: [], // PROJECTZERO-PATCH(W15): its addresses are off, because a webhook sends out what its maker may not read
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/webhooks/`,
  },
  // PROJECTZERO-PATCH(W15) begin
  // A page of its own, outside the settings.
  "setup-guide": { ...projectZeroPage("setup-guide"), href: "/setup" },
  departments: projectZeroPage("departments"),
  roles: projectZeroPage("roles"),
  statuses: projectZeroPage("statuses"),
  labels: projectZeroPage("labels"),
  "sign-in": projectZeroPage("sign-in"),
  email: projectZeroPage("email"),
  ai: projectZeroPage("ai"),
  "connected-apps": projectZeroPage("connected-apps"),
  automations: projectZeroPage("automations"),
  "audit-log": projectZeroPage("audit-log"),
  "emergency-access": projectZeroPage("emergency-access"),
  api: projectZeroPage("api"),
  server: projectZeroPage("server"),
  jobs: projectZeroPage("jobs"),
  // PROJECTZERO-PATCH(W15) end
};

export const WORKSPACE_SETTINGS_ACCESS = Object.fromEntries(
  Object.entries(WORKSPACE_SETTINGS).map(([_, { href, access }]) => [href, access])
);

// PROJECTZERO-PATCH(W15) begin: without billing and webhooks
export const GROUPED_WORKSPACE_SETTINGS: Record<WORKSPACE_SETTINGS_CATEGORY, TWorkspaceSettingsItem[]> = {
  [WORKSPACE_SETTINGS_CATEGORY.ORGANIZATION]: [
    WORKSPACE_SETTINGS["general"],
    WORKSPACE_SETTINGS["members"],
    WORKSPACE_SETTINGS["departments"],
    WORKSPACE_SETTINGS["roles"],
    WORKSPACE_SETTINGS["setup-guide"],
  ],
  [WORKSPACE_SETTINGS_CATEGORY.WORK_ITEMS]: [WORKSPACE_SETTINGS["statuses"], WORKSPACE_SETTINGS["labels"]],
  [WORKSPACE_SETTINGS_CATEGORY.SERVICES]: [
    WORKSPACE_SETTINGS["email"],
    WORKSPACE_SETTINGS["ai"],
    WORKSPACE_SETTINGS["connected-apps"],
    WORKSPACE_SETTINGS["automations"],
    WORKSPACE_SETTINGS["api"],
  ],
  [WORKSPACE_SETTINGS_CATEGORY.SECURITY]: [
    WORKSPACE_SETTINGS["sign-in"],
    WORKSPACE_SETTINGS["audit-log"],
    WORKSPACE_SETTINGS["emergency-access"],
  ],
  [WORKSPACE_SETTINGS_CATEGORY.DATA]: [
    WORKSPACE_SETTINGS["export"],
    WORKSPACE_SETTINGS["server"],
    WORKSPACE_SETTINGS["jobs"],
  ],
};
// PROJECTZERO-PATCH(W15) end
